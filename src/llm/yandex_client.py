"""Клиент YandexGPT через OpenAI-compatible API Yandex Cloud."""

from __future__ import annotations

from src.llm.openai_compat_client import OpenAICompatClient


class YandexClient(OpenAICompatClient):
    """
    YandexGPT через OpenAI-совместимый endpoint.
    https://llm.api.cloud.yandex.net/v1
    """

    YANDEX_BASE_URL = "https://llm.api.cloud.yandex.net/v1"

    def __init__(self, api_key: str, folder_id: str, model: str = "yandexgpt/latest") -> None:
        # Yandex использует model URI: gpt://{folder_id}/{model}
        model_uri = model if model.startswith("gpt://") else f"gpt://{folder_id}/{model}"
        super().__init__(
            api_key=api_key,
            base_url=self.YANDEX_BASE_URL,
            model=model_uri,
        )
