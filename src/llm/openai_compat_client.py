"""OpenAI-совместимый клиент (OpenAI, vLLM, Ollama, MWS Cotype)."""

from __future__ import annotations

import json
from typing import Any

from openai import BadRequestError, OpenAI

from src.llm.base import BaseLLMClient, LLMResponse, ToolCall


class ToolsNotSupportedError(RuntimeError):
    """Модель не поддерживает function calling / tools."""

    def __init__(self, model: str, original: str) -> None:
        self.model = model
        super().__init__(original)


class OpenAICompatClient(BaseLLMClient):
    """Клиент для любого OpenAI-compatible API."""

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
    ) -> None:
        self._model = model
        self._client = OpenAI(api_key=api_key, base_url=base_url)

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        kwargs: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        try:
            completion = self._client.chat.completions.create(**kwargs)
        except BadRequestError as exc:
            err = str(exc).lower()
            if tools and ("does not support tools" in err or "tool" in err and "support" in err):
                raise ToolsNotSupportedError(self._model, str(exc)) from exc
            raise
        choice = completion.choices[0]
        message = choice.message

        tool_calls: list[ToolCall] = []
        if message.tool_calls:
            for tc in message.tool_calls:
                args = tc.function.arguments
                if isinstance(args, str):
                    args = json.loads(args)
                tool_calls.append(
                    ToolCall(
                        id=tc.id,
                        name=tc.function.name,
                        arguments=args,
                    )
                )

        return LLMResponse(
            content=message.content,
            tool_calls=tool_calls,
            raw=completion,
        )
