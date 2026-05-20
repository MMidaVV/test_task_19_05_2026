"""Общая инициализация LLM и оркестратора (CLI и Telegram)."""

from __future__ import annotations

import logging
from typing import Callable

from src.config import settings
from src.llm.base import BaseLLMClient
from src.llm.factory import create_llm_client
from src.orchestrator import Orchestrator
from src.prompts import SYSTEM_PROMPT
from src.session import ChatSession
from src.tools import tool_registry
from src.tools import implementations  # noqa: F401 — регистрация tools
from src.tools.implementations import init_services

logger = logging.getLogger(__name__)

_llm: BaseLLMClient | None = None


def get_llm() -> BaseLLMClient:
    """Синглтон LLM-клиента."""
    global _llm
    if _llm is None:
        init_services(settings.data_dir_path)
        _llm = create_llm_client(settings)
        pii = "вкл" if settings.pii_masking_enabled and settings.is_cloud_llm else "выкл"
        logger.info(
            "LLM-провайдер: %s | маскирование ПДн: %s",
            settings.llm_provider.value,
            pii,
        )
    return _llm


def create_orchestrator(
    on_tool_start: Callable[[str, dict], None] | None = None,
    on_tool_end: Callable[[str, dict, float], None] | None = None,
) -> Orchestrator:
    """Новый оркестратор с отдельной сессией диалога."""
    session = ChatSession(
        system_prompt=SYSTEM_PROMPT,
        max_messages=settings.max_history_messages,
    )
    return Orchestrator(
        llm=get_llm(),
        registry=tool_registry,
        session=session,
        on_tool_start=on_tool_start,
        on_tool_end=on_tool_end,
    )
