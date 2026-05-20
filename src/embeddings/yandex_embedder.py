"""Эмбеддинги через Yandex Cloud (OpenAI-compatible API)."""

from __future__ import annotations

import logging

from openai import OpenAI

from src.embeddings.base import BaseEmbedder
from src.embeddings.hash_embedder import HashEmbedder

logger = logging.getLogger(__name__)

YANDEX_LLM_BASE = "https://llm.api.cloud.yandex.net/v1"


class YandexEmbedder(BaseEmbedder):
    """text-search-doc / text-search-query в Yandex AI Studio."""

    def __init__(self, api_key: str, folder_id: str) -> None:
        self._client = OpenAI(api_key=api_key, base_url=YANDEX_LLM_BASE)
        self._doc_model = f"emb://{folder_id}/text-search-doc/latest"
        self._query_model = f"emb://{folder_id}/text-search-query/latest"
        self._fallback = HashEmbedder()

    @property
    def name(self) -> str:
        return "yandex"

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        try:
            resp = self._client.embeddings.create(model=self._doc_model, input=texts)
            return [item.embedding for item in resp.data]
        except Exception as exc:
            logger.warning("Yandex embeddings недоступны (%s), fallback hash", exc)
            return self._fallback.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        try:
            resp = self._client.embeddings.create(model=self._query_model, input=text)
            return resp.data[0].embedding
        except Exception as exc:
            logger.warning("Yandex query embedding недоступен (%s), fallback hash", exc)
            return self._fallback.embed_query(text)
