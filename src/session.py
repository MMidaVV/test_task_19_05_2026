"""Управление сессией диалога: история, обрезание, state."""

from __future__ import annotations

import re
from typing import Any


class ChatSession:
    """Хранит историю сообщений и состояние сессии."""

    def __init__(self, system_prompt: str, max_messages: int = 15) -> None:
        self._system_prompt = system_prompt
        self._max_messages = max_messages
        self._messages: list[dict[str, Any]] = []
        self.state: dict[str, Any] = {
            "account_id": None,
            "verified": False,
        }

    def _system_message(self) -> dict[str, str]:
        state_hint = ""
        if self.state.get("account_id"):
            state_hint = (
                f"\n\n[Контекст сессии: лицевой счёт абонента = {self.state['account_id']}. "
                "Используй его, если пользователь не указал другой.]"
            )
        return {"role": "system", "content": self._system_prompt + state_hint}

    def add_user_message(self, content: str) -> None:
        self._extract_account_id(content)
        self._messages.append({"role": "user", "content": content})
        self._trim()

    def add_assistant_message(
        self,
        content: str | None = None,
        tool_calls: list[dict[str, Any]] | None = None,
    ) -> None:
        msg: dict[str, Any] = {"role": "assistant"}
        if content:
            msg["content"] = content
        if tool_calls:
            msg["tool_calls"] = tool_calls
        self._messages.append(msg)
        self._trim()

    def add_tool_result(self, tool_call_id: str, name: str, result: str) -> None:
        self._messages.append(
            {
                "role": "tool",
                "tool_call_id": tool_call_id,
                "name": name,
                "content": result,
            }
        )
        self._trim()

    def get_messages_for_llm(self) -> list[dict[str, Any]]:
        """Полный контекст для LLM: system + история."""
        return [self._system_message(), *self._messages]

    def _trim(self) -> None:
        """Обрезать историю: только user/assistant без tool_calls (чистые пары диалога)."""
        if len(self._messages) <= self._max_messages:
            return
        trimmed = self._messages[-self._max_messages :]
        # Убрать «хвосты» tool/tool_calls, если обрезка их оставила
        while trimmed:
            first = trimmed[0]
            if first.get("role") == "tool" or (
                first.get("role") == "assistant" and first.get("tool_calls")
            ):
                trimmed = trimmed[1:]
            else:
                break
        self._messages = trimmed

    def _extract_account_id(self, text: str) -> None:
        """Извлечь лицевой счёт из сообщения пользователя."""
        patterns = [
            r"лицев(?:ой|ого)?\s*(?:сч[её]т)?\s*[:№]?\s*(\d{4,6})",
            r"сч[её]т\s*[:№]?\s*(\d{4,6})",
            r"\b(\d{4})\b",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                account_id = match.group(1)
                self.state["account_id"] = account_id
                self.state["verified"] = True
                break

    def set_account_id(self, account_id: str) -> None:
        self.state["account_id"] = account_id
        self.state["verified"] = True

    def clear(self) -> None:
        self._messages.clear()
        self.state = {"account_id": None, "verified": False}
