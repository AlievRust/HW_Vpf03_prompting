"""Tests for data loading helpers."""

from __future__ import annotations

import json
from pathlib import Path

from prompt_builder.data import extract_json_payload, load_answer_format_text, load_prompt_templates


def test_extract_json_payload_handles_html_code_wrapper() -> None:
    """The repository stores JSON inside <code> blocks."""

    payload = extract_json_payload('<code class="language-JSON">{ "value": 42 }</code>')
    assert payload == {"value": 42}


def test_load_prompt_templates_reads_prompt_catalog(tmp_path: Path) -> None:
    """Prompt templates should be converted to validated models."""

    prompts_file = tmp_path / "prompts.json"
    prompts_file.write_text(
        '<code class="language-JSON">{ "prompts": ['
        '{ "id": 1, "name": "Example", "role": "Role", "context": "Context", '
        '"question": "Question", "format": "Format", "test_input": "Input" }'
        "] }</code>",
        encoding="utf-8",
    )

    templates = load_prompt_templates(prompts_file)

    assert len(templates) == 1
    assert templates[0].name == "Example"
    assert templates[0].as_field_map()["question"] == "Question"


def test_load_answer_format_text_pretty_prints_json(tmp_path: Path) -> None:
    """Answer format should be normalized into formatted JSON text."""

    answer_format_file = tmp_path / "answer_format.json"
    answer_format_file.write_text(
        '<code class="language-JSON">{ "title": "...", "steps": ["..."], "notes": ["..."] }</code>',
        encoding="utf-8",
    )

    expected = json.dumps(
        {"title": "...", "steps": ["..."], "notes": ["..."]},
        ensure_ascii=False,
        indent=2,
    )

    assert load_answer_format_text(answer_format_file) == expected

