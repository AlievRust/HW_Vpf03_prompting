"""Flask web application for the prompt builder."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from flask import Flask, current_app, jsonify, render_template, request

from .data import load_prompt_catalog
from .openai_service import OpenAIService
from .prompting import (
    FIELD_GENERATION_MAX_TOKENS,
    assemble_prompt,
    build_field_generation_prompt,
    format_model_response,
    resolve_prompt_draft,
    selected_fields_from_form,
)


def _repo_root() -> Path:
    """Return the repository root regardless of the installation mode."""

    return Path(__file__).resolve().parents[2]


def _parse_temperature(value: str | None, default: float) -> float:
    """Validate the temperature control coming from the form."""

    if value is None or not value.strip():
        return default

    temperature = float(value)
    if not 0.0 <= temperature <= 2.0:
        raise ValueError("Temperature must be between 0 and 2.")
    return temperature


def _parse_max_tokens(value: str | None, default: int) -> int:
    """Validate the token budget coming from the form."""

    if value is None or not value.strip():
        return default

    max_tokens = int(value)
    if max_tokens <= 0:
        raise ValueError("max_tokens must be a positive integer.")
    return max_tokens


def _result_context(
    *,
    error: str | None = None,
    response_text: str | None = None,
    assembled_prompt: str | None = None,
    source_label: str | None = None,
    selected_fields: tuple[str, ...] = (),
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> dict[str, Any]:
    """Shared context for the HTMX result partial."""

    return {
        "error": error,
        "response_text": response_text,
        "assembled_prompt": assembled_prompt,
        "source_label": source_label,
        "selected_fields": selected_fields,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }


def _parse_field_selection(form_data: Any, field_name: str) -> bool:
    """Check whether a field is enabled in the submitted form."""

    return form_data.get(f"include_{field_name}") == "on"


def create_app(
    test_config: dict[str, Any] | None = None,
    *,
    catalog=None,
    llm_service=None,
) -> Flask:
    """Application factory used by Flask CLI and tests."""

    load_dotenv()
    app = Flask(__name__)

    repo_root = _repo_root()
    if catalog is None:
        catalog = load_prompt_catalog(repo_root / "prompts.json", repo_root / "answer_format.json")

    app.config.from_mapping(
        PROMPT_CATALOG=catalog,
        DEFAULT_TEMPERATURE=0.7,
        DEFAULT_MAX_TOKENS=1024,
        OPENAI_MODEL=os.environ.get("OPENAI_MODEL", "gpt-5.4-nano-2026-03-17"),
        LLM_SERVICE=llm_service,
    )
    if test_config:
        app.config.update(test_config)

    @app.get("/")
    def index() -> str:
        """Render the main form."""

        prompt_catalog = current_app.config["PROMPT_CATALOG"]
        return render_template(
            "index.html",
            templates=prompt_catalog.templates,
            templates_payload=prompt_catalog.template_payload(),
            answer_format_text=prompt_catalog.answer_format_text,
            default_temperature=current_app.config["DEFAULT_TEMPERATURE"],
            default_max_tokens=current_app.config["DEFAULT_MAX_TOKENS"],
        )

    @app.post("/generate")
    def generate() -> Any:
        """Handle the HTMX submission and return only the result fragment."""

        prompt_catalog = current_app.config["PROMPT_CATALOG"]
        selected_template = None

        template_id = (request.form.get("template_id") or "custom").strip()
        if template_id and template_id != "custom":
            try:
                selected_template = prompt_catalog.template_by_id(int(template_id))
            except ValueError:
                selected_template = None

        try:
            temperature = _parse_temperature(
                request.form.get("temperature"),
                current_app.config["DEFAULT_TEMPERATURE"],
            )
            max_tokens = _parse_max_tokens(
                request.form.get("max_tokens"),
                current_app.config["DEFAULT_MAX_TOKENS"],
            )
        except ValueError as exc:
            return (
                render_template(
                    "partials/result.html",
                    **_result_context(error=str(exc)),
                ),
                400,
            )

        draft = resolve_prompt_draft(
            request.form,
            selected_template,
            prompt_catalog.answer_format_text,
        )
        if not draft.fields["question"].strip():
            return (
                render_template(
                    "partials/result.html",
                    **_result_context(error="Введите собственный вопрос или выберите готовый шаблон."),
                ),
                400,
            )

        selected_fields = selected_fields_from_form(request.form)
        assembled_prompt = assemble_prompt(draft.fields, selected_fields)

        llm_service = current_app.config.get("LLM_SERVICE")
        if llm_service is None:
            try:
                llm_service = OpenAIService.from_env()
            except RuntimeError as exc:
                return (
                    render_template(
                        "partials/result.html",
                        **_result_context(
                            error=str(exc),
                            assembled_prompt=assembled_prompt,
                            source_label=draft.source_label,
                            selected_fields=selected_fields,
                            temperature=temperature,
                            max_tokens=max_tokens,
                        ),
                    ),
                    500,
                )

        try:
            response_text = llm_service.generate(
                assembled_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except Exception as exc:  # pragma: no cover - network and SDK failure path
            return (
                render_template(
                    "partials/result.html",
                    **_result_context(
                        error=f"Не удалось получить ответ от OpenAI: {exc}",
                        assembled_prompt=assembled_prompt,
                        source_label=draft.source_label,
                        selected_fields=selected_fields,
                        temperature=temperature,
                        max_tokens=max_tokens,
                    ),
                ),
                502,
            )

        return render_template(
            "partials/result.html",
            **_result_context(
                response_text=format_model_response(response_text),
                assembled_prompt=assembled_prompt,
                source_label=draft.source_label,
                selected_fields=selected_fields,
                temperature=temperature,
                max_tokens=max_tokens,
            ),
        )

    @app.post("/generate-field")
    def generate_field() -> Any:
        """Generate a single prompt field and return it as JSON."""

        prompt_catalog = current_app.config["PROMPT_CATALOG"]
        field_name = (request.form.get("field_name") or "").strip()
        if field_name not in FIELD_GENERATION_MAX_TOKENS:
            return jsonify({"error": f"Unsupported field: {field_name}"}), 400

        if not _parse_field_selection(request.form, field_name):
            return jsonify({"error": "Field is disabled."}), 400

        template_id = (request.form.get("template_id") or "custom").strip()
        selected_template = None
        if template_id and template_id != "custom":
            try:
                selected_template = prompt_catalog.template_by_id(int(template_id))
            except ValueError:
                selected_template = None

        draft = resolve_prompt_draft(
            request.form,
            selected_template,
            prompt_catalog.answer_format_text,
        )
        if not draft.fields["question"].strip():
            return jsonify({"error": "Введите вопрос или выберите готовый шаблон."}), 400

        temperature = _parse_temperature(
            request.form.get("temperature"),
            current_app.config["DEFAULT_TEMPERATURE"],
        )

        field_prompt = build_field_generation_prompt(
            field_name,
            question=draft.fields["question"],
            templates=prompt_catalog.templates,
            current_fields=draft.fields,
            selected_template=selected_template,
        )

        llm_service = current_app.config.get("LLM_SERVICE")
        if llm_service is None:
            try:
                llm_service = OpenAIService.from_env()
            except RuntimeError as exc:
                return jsonify({"error": str(exc)}), 500

        try:
            generated_value = llm_service.generate(
                field_prompt,
                temperature=temperature,
                max_tokens=FIELD_GENERATION_MAX_TOKENS[field_name],
            )
        except Exception as exc:  # pragma: no cover - network and SDK failure path
            return jsonify({"error": f"Не удалось сгенерировать поле: {exc}"}), 502

        return jsonify(
            {
                "field_name": field_name,
                "value": generated_value.strip(),
            }
        )

    return app
