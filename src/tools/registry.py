"""Реестр инструментов и декоратор @tool."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class RegisteredTool:
    """Зарегистрированный инструмент."""

    name: str
    schema: dict[str, Any]
    func: Callable[..., dict[str, Any]]


class ToolRegistry:
    """Реестр tools для function calling. Оркестратор не знает о конкретных tools."""

    def __init__(self) -> None:
        self._tools: dict[str, RegisteredTool] = {}

    def register(self, name: str, schema: dict[str, Any], func: Callable[..., dict[str, Any]]) -> None:
        self._tools[name] = RegisteredTool(name=name, schema=schema, func=func)

    def get(self, name: str) -> RegisteredTool | None:
        return self._tools.get(name)

    def list_schemas(self) -> list[dict[str, Any]]:
        """Список JSON Schema для передачи в LLM."""
        return [t.schema for t in self._tools.values()]

    def execute(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Выполнить tool по имени."""
        tool = self._tools.get(name)
        if tool is None:
            return {
                "status": "error",
                "message": f"Инструмент '{name}' не существует",
            }
        try:
            return tool.func(**arguments)
        except TypeError as exc:
            return {
                "status": "error",
                "message": f"Некорректные аргументы для '{name}': {exc}",
            }


# Глобальный реестр
tool_registry = ToolRegistry()


def tool(schema: dict[str, Any]) -> Callable:
    """Декоратор регистрации инструмента в глобальном реестре."""

    def decorator(func: Callable[..., dict[str, Any]]) -> Callable[..., dict[str, Any]]:
        name = schema.get("function", {}).get("name") or func.__name__
        tool_registry.register(name, schema, func)
        return func

    return decorator
