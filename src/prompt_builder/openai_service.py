"""OpenAI client wrapper used by the Flask app."""

from __future__ import annotations

import os
from collections.abc import Mapping

from openai import OpenAI


class OpenAIService:
    """Small wrapper around the OpenAI Responses API."""

    def __init__(self, api_key: str, model: str, base_url: str | None = None) -> None:
        client_kwargs: dict[str, str] = {"api_key": api_key}
        if base_url:
            client_kwargs["base_url"] = base_url

        self._client = OpenAI(**client_kwargs)
        self._model = model

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "OpenAIService":
        """Construct the service from environment variables."""

        source = env or os.environ
        api_key = source.get("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not set.")

        model = source.get("OPENAI_MODEL", "gpt-5.4-nano-2026-03-17").strip()
        base_url = source.get("OPENAI_BASE_URL", "").strip() or None
        return cls(api_key=api_key, model=model, base_url=base_url)

    def generate(self, prompt_text: str, temperature: float, max_tokens: int) -> str:
        """Send a prompt to the model and return the final text."""

        response = self._client.responses.create(
            model=self._model,
            input=[
                {
                    "role": "system",
                    "content": "Отвечай по-русски. Следуй инструкциям пользователя и не добавляй лишних пояснений.",
                },
                {
                    "role": "user",
                    "content": prompt_text,
                },
            ],
            temperature=temperature,
            max_output_tokens=max_tokens,
        )

        response_text = getattr(response, "output_text", "") or self._extract_text(response)
        response_text = response_text.strip()
        if not response_text:
            raise RuntimeError("OpenAI API returned an empty response.")
        return response_text

    def _extract_text(self, response: object) -> str:
        """Best-effort fallback for SDK response shapes."""

        chunks: list[str] = []
        output_items = getattr(response, "output", [])
        for item in output_items or []:
            content_items = getattr(item, "content", [])
            for content_item in content_items or []:
                text = getattr(content_item, "text", "")
                if text:
                    chunks.append(text)
        return "\n".join(chunks)

