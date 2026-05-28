"""Build prompt text from template data and form inputs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Iterable, Mapping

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

