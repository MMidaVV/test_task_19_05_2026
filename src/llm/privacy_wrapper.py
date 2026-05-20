"""Обёртка LLM: маскирование ПДн перед облачным запросом."""

from __future__ import annotations

from typing import Any

from src.llm.base import BaseLLMClient, LLMResponse
from src.privacy.pii_masker import PiiMasker


class PrivacyAwareLLMClient(BaseLLMClient):
    """Маскирует сообщения перед chat(); восстанавливает ответ и аргументы tools."""

    def __init__(self, inner: BaseLLMClient, masker: PiiMasker | None = None) -> None:
        self._inner = inner
        self._masker = masker or PiiMasker()

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        self._masker.reset()
        safe_messages = self._masker.mask_messages(messages)
        response = self._inner.chat(safe_messages, tools=tools)

        for tc in response.tool_calls:
            tc.arguments = self._masker.unmask_value(tc.arguments)

        if response.content:
            response.content = self._masker.unmask_text(response.content)
        return response
