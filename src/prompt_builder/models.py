"""Data models for prompt templates and app catalog."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from pydantic import BaseModel, ConfigDict


FIELD_NAMES: Final[tuple[str, ...]] = ("role", "context", "question", "format", "test_input")


class PromptTemplate(BaseModel):
    """Normalized representation of one prompt template from prompts.json."""

    model_config = ConfigDict(extra="ignore")

    id: int
    name: str
    role: str
    context: str
    question: str
    format: str
    test_input: str

    def as_field_map(self) -> dict[str, str]:
        """Return template fields in the order used by the builder."""

        return {field_name: getattr(self, field_name) for field_name in FIELD_NAMES}


@dataclass(slots=True)
class PromptCatalog:
    """Bundle of prompt templates and the default answer format."""

    templates: list[PromptTemplate]
    answer_format_text: str

    def template_by_id(self, template_id: int) -> PromptTemplate | None:
        """Return a template by numeric id."""

        for template in self.templates:
            if template.id == template_id:
                return template
        return None

    def template_payload(self) -> list[dict[str, object]]:
        """Return serializable template data for the browser."""

        return [template.model_dump() for template in self.templates]

