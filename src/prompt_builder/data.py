"""Load and normalize project data files."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .models import PromptCatalog, PromptTemplate

CODE_TAG_PATTERN = re.compile(r"^\s*<code\b[^>]*>(?P<body>.*)</code>\s*$", re.IGNORECASE | re.DOTALL)


def extract_json_payload(raw_text: str) -> Any:
    """Extract JSON from the HTML-wrapped files used in this repository."""

    stripped = raw_text.strip()
    match = CODE_TAG_PATTERN.match(stripped)
    if match is not None:
        stripped = match.group("body").strip()
    return json.loads(stripped)


def load_prompt_templates(prompts_path: Path) -> list[PromptTemplate]:
    """Read prompts.json and convert every item to a validated model."""

    payload = extract_json_payload(prompts_path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        raw_templates = payload.get("prompts", [])
    else:
        raw_templates = payload

    templates: list[PromptTemplate] = []
    for raw_template in raw_templates:
        templates.append(PromptTemplate.model_validate(raw_template))
    return templates


def load_answer_format_text(answer_format_path: Path) -> str:
    """Read answer_format.json and render it as a pretty JSON string."""

    payload = extract_json_payload(answer_format_path.read_text(encoding="utf-8"))
    return json.dumps(payload, ensure_ascii=False, indent=2)


def load_prompt_catalog(prompts_path: Path, answer_format_path: Path) -> PromptCatalog:
    """Load the complete prompt catalog used by the web app."""

    return PromptCatalog(
        templates=load_prompt_templates(prompts_path),
        answer_format_text=load_answer_format_text(answer_format_path),
    )

