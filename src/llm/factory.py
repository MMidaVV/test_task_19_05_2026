"""Фабрика LLM-клиентов по конфигурации."""

from __future__ import annotations

from src.config import LLMProvider, Settings
from src.llm.base import BaseLLMClient
from src.llm.openai_compat_client import OpenAICompatClient
from src.llm.privacy_wrapper import PrivacyAwareLLMClient
from src.llm.yandex_client import YandexClient


def _create_raw_llm_client(config: Settings) -> BaseLLMClient:
    """Создать клиент без обёртки приватности."""
    if config.llm_provider == LLMProvider.YANDEX:
        if not config.yandex_api_key or not config.yandex_folder_id:
            raise ValueError("YANDEX_API_KEY и YANDEX_FOLDER_ID обязательны в .env")
        return YandexClient(
            api_key=config.yandex_api_key,
            folder_id=config.yandex_folder_id,
            model=config.yandex_model,
        )

    return OpenAICompatClient(
        api_key=config.openai_api_key,
        base_url=config.openai_base_url,
        model=config.openai_model,
    )


def create_llm_client(config: Settings) -> BaseLLMClient:
    """Создать LLM-клиент с маскированием ПДн для облачного YandexGPT."""
    client = _create_raw_llm_client(config)
    if config.pii_masking_enabled and config.is_cloud_llm:
        client = PrivacyAwareLLMClient(client)
    return client
