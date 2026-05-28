"""Build prompt text from template data and form inputs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

from .models import FIELD_NAMES, PromptTemplate

FIELD_LABELS: dict[str, str] = {
    "role": "Роль",
    "context": "Контекст",
    "question": "Вопрос",
    "format": "Формат ответа",
    "test_input": "Тестовый ввод",
}

CUSTOM_ROLE = "Ты - полезный помощник, который отвечает ясно, структурно и по делу."
CUSTOM_CONTEXT = "Пользователь сформулировал собственный вопрос."
CUSTOM_TEST_INPUT = "Собственный запрос пользователя."

FIELD_GENERATION_INSTRUCTIONS: dict[str, str] = {
    "role": (
        "Дай название профессии или роли, которая лучше всего разбирается в этой теме. "
        "Ответь только короткой фразой без пояснений, кавычек, списков и markdown."
    ),
    "context": (
        "Сформулируй краткий контекст задачи: что нужно сделать, на что обратить внимание "
        "и в каких условиях должен работать ответ. Ответь только готовым текстом без пояснений."
    ),
    "test_input": (
        "Сгенерируй полезный тестовый пример или входные данные, чтобы можно было проверить качество ответа. "
        "Ответь только текстом без пояснений, кавычек, списков и markdown."
    ),
}

FIELD_GENERATION_LABELS: dict[str, str] = {
    "role": "ROLE",
    "context": "CONTEXT",
    "test_input": "TEST INPUT",
}

FIELD_GENERATION_MAX_TOKENS: dict[str, int] = {
    "role": 48,
    "context": 128,
    "test_input": 128,
}


@dataclass(slots=True)
class PromptDraft:
    """Resolved set of fields ready for prompt assembly."""

    source_label: str
    fields: dict[str, str]


def _shorten(text: str, limit: int = 120) -> str:
    """Keep generated helper text readable."""

    cleaned = text.strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 3].rstrip() + "..."


def build_custom_fields(question: str, answer_format_text: str) -> dict[str, str]:
    """Generate fallback fields for a user-written question."""

    normalized_question = question.strip()
    preview = _shorten(normalized_question)
    context = CUSTOM_CONTEXT
    if preview:
        context = f"{CUSTOM_CONTEXT} Вопрос: {preview}"

    test_input = CUSTOM_TEST_INPUT
    if preview:
        test_input = f"Проверочный ввод: {preview}"

    return {
        "role": CUSTOM_ROLE,
        "context": context,
        "question": normalized_question,
        "format": answer_format_text,
        "test_input": test_input,
    }


def resolve_prompt_draft(
    form_data: Mapping[str, str],
    template: PromptTemplate | None,
    answer_format_text: str,
) -> PromptDraft:
    """Combine form data, template defaults and custom fallbacks."""

    custom_fields = build_custom_fields(form_data.get("question", ""), answer_format_text)
    template_fields = template.as_field_map() if template is not None else {}

    resolved_fields: dict[str, str] = {}
    for field_name in FIELD_NAMES:
        value = (form_data.get(field_name) or "").strip()
        if not value:
            value = template_fields.get(field_name, custom_fields[field_name])
        resolved_fields[field_name] = value

    source_label = template.name if template is not None else "Свой вопрос"
    return PromptDraft(source_label=source_label, fields=resolved_fields)


def selected_fields_from_form(form_data: Mapping[str, str]) -> tuple[str, ...]:
    """Return the ordered list of enabled fields from checkbox state."""

    enabled = tuple(
        field_name for field_name in FIELD_NAMES if form_data.get(f"include_{field_name}") == "on"
    )
    return enabled or FIELD_NAMES


def assemble_prompt(fields: Mapping[str, str], selected_fields: Iterable[str]) -> str:
    """Build the final prompt text passed to the model."""

    selected_set = set(selected_fields)
    parts = ["Собери ответ на основе следующих данных."]

    for field_name in FIELD_NAMES:
        if field_name not in selected_set:
            continue

        field_value = fields.get(field_name, "").strip()
        if not field_value:
            continue

        parts.append(f"{FIELD_LABELS[field_name]}:\n{field_value}")

    return "\n\n".join(parts)


def format_model_response(raw_text: str) -> str:
    """Pretty-print JSON-like output when the model returns valid JSON."""

    stripped = raw_text.strip()
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError:
        return stripped

    if isinstance(parsed, (dict, list)):
        return json.dumps(parsed, ensure_ascii=False, indent=2)
    return stripped


def _template_example_lines(template: PromptTemplate) -> list[str]:
    """Build a compact example block from a prompt template."""

    field_map = template.as_field_map()
    return [
        f"- {template.name}",
        f"  role: {field_map['role']}",
        f"  context: {field_map['context']}",
        f"  question: {field_map['question']}",
        f"  format: {field_map['format']}",
        f"  test_input: {field_map['test_input']}",
    ]


def _render_template_examples(
    templates: Sequence[PromptTemplate],
    field_name: str,
    selected_template: PromptTemplate | None = None,
    limit: int = 2,
) -> str:
    """Render a few prompts.json snippets to guide the model."""

    examples: list[str] = []
    seen_ids: set[int] = set()

    if selected_template is not None:
        examples.extend(_template_example_lines(selected_template))
        seen_ids.add(selected_template.id)

    for template in templates:
        if template.id in seen_ids:
            continue
        examples.extend(_template_example_lines(template))
        seen_ids.add(template.id)
        if len(seen_ids) >= limit:
            break

    return "\n".join(examples)


def build_field_generation_prompt(
    field_name: str,
    *,
    question: str,
    templates: Sequence[PromptTemplate],
    current_fields: Mapping[str, str] | None = None,
    selected_template: PromptTemplate | None = None,
) -> str:
    """Build a specialized prompt for generating a single field value."""

    if field_name not in FIELD_GENERATION_INSTRUCTIONS:
        raise ValueError(f"Unsupported field for generation: {field_name}")

    normalized_question = question.strip()
    if not normalized_question and selected_template is not None:
        normalized_question = selected_template.question.strip()

    context_lines: list[str] = []
    if current_fields:
        for name in FIELD_NAMES:
            if name == field_name:
                continue
            value = (current_fields.get(name) or "").strip()
            if value:
                context_lines.append(f"- {name}: {value}")

    examples_text = _render_template_examples(
        templates,
        field_name,
        selected_template=selected_template,
    )

    parts = [
        "Ты помогаешь заполнять отдельное поле промпта для работы с LLM.",
        f"Поле для генерации: {FIELD_GENERATION_LABELS[field_name]}",
        "Тема пользователя:",
        normalized_question or "Не указана",
        "Инструкция:",
        FIELD_GENERATION_INSTRUCTIONS[field_name],
    ]

    if context_lines:
        parts.extend([
            "Уже заполненные поля:",
            *context_lines,
        ])

    parts.extend([
        "Примеры из prompts.json:",
        examples_text,
        f"Верни только значение для поля {FIELD_GENERATION_LABELS[field_name]}.",
    ])

    return "\n".join(parts)
