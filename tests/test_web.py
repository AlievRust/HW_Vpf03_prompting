"""Integration-style tests for the Flask routes."""

from __future__ import annotations

from pathlib import Path

from prompt_builder.data import load_prompt_catalog
from prompt_builder.web import create_app


class FakeLLMService:
    """Simple test double for the OpenAI wrapper."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, float, int]] = []

    def generate(self, prompt_text: str, temperature: float, max_tokens: int) -> str:
        self.calls.append((prompt_text, temperature, max_tokens))
        if "Поле для генерации: ROLE" in prompt_text:
            return "эксперт по напоминаниям"
        return '{"title": "Готово", "steps": ["Шаг 1"], "notes": ["Заметка"]}'


def _write_catalog_files(tmp_path: Path) -> tuple[Path, Path]:
    prompts_file = tmp_path / "prompts.json"
    prompts_file.write_text(
        '<code class="language-JSON">{ "prompts": ['
        '{ "id": 1, "name": "Example", "role": "Role", "context": "Context", '
        '"question": "Question", "format": "Format", "test_input": "Input" }'
        "] }</code>",
        encoding="utf-8",
    )

    answer_format_file = tmp_path / "answer_format.json"
    answer_format_file.write_text(
        '<code class="language-JSON">{ "title": "...", "steps": ["..."], "notes": ["..."] }</code>',
        encoding="utf-8",
    )
    return prompts_file, answer_format_file


def test_index_route_renders_page(tmp_path: Path) -> None:
    """The main form should render without requiring OpenAI credentials."""

    prompts_file, answer_format_file = _write_catalog_files(tmp_path)
    catalog = load_prompt_catalog(prompts_file, answer_format_file)
    app = create_app({"TESTING": True}, catalog=catalog)

    client = app.test_client()
    response = client.get("/")

    assert response.status_code == 200
    assert b"Prompt Builder" in response.data
    assert b"template_id" in response.data


def test_generate_route_returns_htmx_fragment(tmp_path: Path) -> None:
    """The generation endpoint should render the result partial."""

    prompts_file, answer_format_file = _write_catalog_files(tmp_path)
    catalog = load_prompt_catalog(prompts_file, answer_format_file)
    fake_service = FakeLLMService()
    app = create_app({"TESTING": True}, catalog=catalog, llm_service=fake_service)

    client = app.test_client()
    response = client.post(
        "/generate",
        data={
            "template_id": "custom",
            "question": "Как быстро объяснить блокчейн?",
            "include_role": "on",
            "include_context": "on",
            "include_question": "on",
            "include_format": "on",
            "include_test_input": "on",
            "temperature": "0.4",
            "max_tokens": "256",
        },
    )

    assert response.status_code == 200
    response_text = response.get_data(as_text=True)
    assert "Готово" in response_text
    assert "Собранный prompt" in response_text
    assert fake_service.calls, "The fake OpenAI service should be invoked."
    prompt_text, temperature, max_tokens = fake_service.calls[0]
    assert "Как быстро объяснить блокчейн?" in prompt_text
    assert temperature == 0.4
    assert max_tokens == 256


def test_generate_field_route_returns_json_value(tmp_path: Path) -> None:
    """The field generation endpoint should fill a single textarea."""

    prompts_file, answer_format_file = _write_catalog_files(tmp_path)
    catalog = load_prompt_catalog(prompts_file, answer_format_file)
    fake_service = FakeLLMService()
    app = create_app({"TESTING": True}, catalog=catalog, llm_service=fake_service)

    client = app.test_client()
    response = client.post(
        "/generate-field",
        data={
            "field_name": "role",
            "template_id": "custom",
            "question": "напоминание пить воду",
            "role": "",
            "context": "",
            "format": "",
            "test_input": "",
            "include_role": "on",
            "include_context": "on",
            "include_question": "on",
            "include_format": "on",
            "include_test_input": "on",
            "temperature": "0.3",
        },
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["field_name"] == "role"
    assert payload["value"] == "эксперт по напоминаниям"
    assert fake_service.calls, "The fake OpenAI service should be invoked."
    prompt_text, temperature, max_tokens = fake_service.calls[0]
    assert "напоминание пить воду" in prompt_text
    assert "Поле для генерации: ROLE" in prompt_text
    assert temperature == 0.3
    assert max_tokens == 48
