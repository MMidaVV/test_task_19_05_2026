"""Оркестратор диалога: цикл User -> LLM -> Tool -> LLM -> User."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Callable

from src.llm.base import BaseLLMClient, LLMResponse
from src.session import ChatSession
from src.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

MAX_TOOL_ITERATIONS = 10


class Orchestrator:
    """
    Управляет multi-turn tool calling.
    Не знает о конкретных инструментах — только о ToolRegistry.
    """

    def __init__(
        self,
        llm: BaseLLMClient,
        registry: ToolRegistry,
        session: ChatSession,
        on_tool_start: Callable[[str, dict], None] | None = None,
        on_tool_end: Callable[[str, dict, float], None] | None = None,
    ) -> None:
        self._llm = llm
        self._registry = registry
        self._session = session
        self._on_tool_start = on_tool_start
        self._on_tool_end = on_tool_end

    def process_user_message(self, user_text: str) -> str:
        """Обработать сообщение пользователя и вернуть финальный ответ."""
        logger.info(">>> User: %s", user_text)
        self._session.add_user_message(user_text)

        # Промежуточные tool_calls храним только в рамках текущего запроса.
        # В постоянную историю пишем user + финальный ответ ассистента —
        # иначе Yandex/OpenAI ломаются на «осиротевших» tool_call id при обрезании.
        turn_messages: list[dict[str, Any]] = []

        for iteration in range(MAX_TOOL_ITERATIONS):
            messages = self._session.get_messages_for_llm() + turn_messages
            tools = self._registry.list_schemas()

            logger.debug("LLM request (iteration %d), messages=%d", iteration, len(messages))
            response = self._llm.chat(messages, tools=tools)

            if not response.has_tool_calls:
                text = response.content or "Извините, не удалось сформировать ответ."
                logger.info("<<< LLM: text response (iteration %d)", iteration)
                logger.info("<<< Assistant: %s", text)
                self._session.add_assistant_message(content=text)
                return text

            tool_names = [tc.name for tc in response.tool_calls]
            logger.info("<<< LLM: tool_calls %s (iteration %d)", tool_names, iteration)

            tool_calls_payload = self._format_tool_calls_for_history(response)
            assistant_tool_msg: dict[str, Any] = {"role": "assistant", "tool_calls": tool_calls_payload}
            if response.content:
                assistant_tool_msg["content"] = response.content
            turn_messages.append(assistant_tool_msg)

            for tc in response.tool_calls:
                if self._on_tool_start:
                    self._on_tool_start(tc.name, tc.arguments)

                start = time.perf_counter()
                result = self._registry.execute(tc.name, tc.arguments)
                duration = time.perf_counter() - start

                logger.info(
                    "Tool %s(%s) -> %s [%.3fs]",
                    tc.name,
                    tc.arguments,
                    result.get("status"),
                    duration,
                )

                if self._on_tool_end:
                    self._on_tool_end(tc.name, result, duration)

                result_json = json.dumps(result, ensure_ascii=False)
                turn_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": tc.name,
                        "content": result_json,
                    }
                )

        fallback = (
            "Превышено максимальное число вызовов инструментов. Попробуйте упростить запрос."
        )
        logger.warning("<<< Assistant: %s", fallback)
        return fallback

    @staticmethod
    def _format_tool_calls_for_history(response: LLMResponse) -> list[dict[str, Any]]:
        return [
            {
                "id": tc.id,
                "type": "function",
                "function": {
                    "name": tc.name,
                    "arguments": json.dumps(tc.arguments, ensure_ascii=False),
                },
            }
            for tc in response.tool_calls
        ]
