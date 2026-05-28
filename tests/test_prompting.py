"""Tests for prompt assembly helpers."""

from __future__ import annotations

from prompt_builder.models import PromptTemplate
from prompt_builder.prompting import (
    FIELD_NAMES,
    assemble_prompt,
    build_custom_fields,
    build_field_generation_prompt,
    resolve_prompt_draft,
    selected_fields_from_form,
)


def test_build_custom_fields_uses_question_preview() -> None:
    """Custom question mode should auto-generate helper fields."""

    fields = build_custom_fields("Как кратко объяснить блокчейн?", '{"title": "..."}')

    assert fields["question"] == "Как кратко объяснить блокчейн?"
    assert "Пользователь сформулировал собственный вопрос" in fields["context"]
    assert fields["format"] == '{"title": "..."}'
    assert "Проверочный ввод" in fields["test_input"]


def test_resolve_prompt_draft_prefers_template_values_when_form_is_sparse() -> None:
    """Missing form fields should fall back to the selected template."""

    template = PromptTemplate(
        id=7,
        name="Demo",
        role="Template role",
        context="Template context",
        question="Template question",
        format="Template format",
        test_input="Template input",
    )

    draft = resolve_prompt_draft({"question": "", "role": ""}, template, '{"title":"..."}')

    assert draft.source_label == "Demo"
    assert draft.fields["question"] == "Template question"
    assert draft.fields["role"] == "Template role"
    assert draft.fields["format"] == "Template format"


def test_assemble_prompt_keeps_field_order_and_honors_checkbox_selection() -> None:
    """Prompt sections should be rendered in a predictable order."""

    fields = {
        "role": "Role text",
        "context": "Context text",
        "question": "Question text",
        "format": "Format text",
        "test_input": "Input text",
    }

    prompt = assemble_prompt(fields, ["question", "role", "format"])

    assert "Role text" in prompt
    assert "Question text" in prompt
    assert "Format text" in prompt
    assert "Context text" not in prompt
    assert prompt.index("Роль") < prompt.index("Вопрос") < prompt.index("Формат ответа")


def test_selected_fields_default_to_all_when_nothing_is_checked() -> None:
    """A completely unchecked form should still produce a usable prompt."""

    assert selected_fields_from_form({}) == FIELD_NAMES


def test_build_field_generation_prompt_includes_examples_and_instructions() -> None:
    """Single-field generation prompt should include prompts.json snippets."""

    template = PromptTemplate(
        id=1,
        name="Example",
        role="Template role",
        context="Template context",
        question="Template question",
        format="Template format",
        test_input="Template input",
    )

    prompt = build_field_generation_prompt(
        "role",
        question="напоминание пить воду",
        templates=[template],
        current_fields={
            "role": "",
            "context": "Текущий контекст",
            "question": "напоминание пить воду",
            "format": "Текущий формат",
            "test_input": "",
        },
    )

    assert "Поле для генерации: ROLE" in prompt
    assert "Дай название профессии или роли" in prompt
    assert "Примеры из prompts.json" in prompt
    assert "Template role" in prompt
    assert "Текущий контекст" in prompt
