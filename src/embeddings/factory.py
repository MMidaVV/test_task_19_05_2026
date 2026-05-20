"""Фабрика эмбеддеров по настройкам."""

from __future__ import annotations

from src.config import EmbeddingProvider, Settings
from src.embeddings.base import BaseEmbedder
from src.embeddings.hash_embedder import HashEmbedder
from src.embeddings.yandex_embedder import YandexEmbedder


def create_embedder(config: Settings) -> BaseEmbedder:
    if config.embedding_provider == EmbeddingProvider.YANDEX:
        if config.yandex_api_key and config.yandex_folder_id:
            return YandexEmbedder(config.yandex_api_key, config.yandex_folder_id)
        return HashEmbedder()
    return HashEmbedder()
