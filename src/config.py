"""Загрузка и валидация конфигурации из .env."""

from __future__ import annotations

from enum import Enum
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class LLMProvider(str, Enum):
    YANDEX = "yandex"
    OPENAI_COMPAT = "openai_compat"


class EmbeddingProvider(str, Enum):
    HASH = "hash"
    YANDEX = "yandex"


class Settings(BaseSettings):
    """Настройки приложения."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_provider: LLMProvider = Field(default=LLMProvider.OPENAI_COMPAT, alias="LLM_PROVIDER")

    openai_api_key: str = Field(default="ollama", alias="OPENAI_API_KEY")
    openai_base_url: str = Field(
        default="http://localhost:11434/v1", alias="OPENAI_BASE_URL"
    )
    openai_model: str = Field(default="llama3.1", alias="OPENAI_MODEL")

    yandex_api_key: str = Field(default="", alias="YANDEX_API_KEY")
    yandex_folder_id: str = Field(default="", alias="YANDEX_FOLDER_ID")
    yandex_model: str = Field(default="yandexgpt/latest", alias="YANDEX_MODEL")

    embedding_provider: EmbeddingProvider = Field(
        default=EmbeddingProvider.HASH, alias="EMBEDDING_PROVIDER"
    )

    pii_masking_enabled: bool = Field(default=True, alias="PII_MASKING_ENABLED")

    telegram_bot_token: str = Field(default="", alias="TELEGRAM_BOT_TOKEN")
    max_history_messages: int = Field(default=15, alias="MAX_HISTORY_MESSAGES")
    data_dir: str = Field(default="data", alias="DATA_DIR")

    @property
    def data_dir_path(self) -> Path:
        path = Path(self.data_dir)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path

    @property
    def is_cloud_llm(self) -> bool:
        return self.llm_provider == LLMProvider.YANDEX


settings = Settings()
