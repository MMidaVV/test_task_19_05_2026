"""Сервис базы знаний (FAQ) с RAG: эмбеддинги + косинусная близость."""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any

from src.embeddings.base import BaseEmbedder
from src.embeddings.hash_embedder import HashEmbedder

logger = logging.getLogger(__name__)


class KnowledgeBaseService:
    """FAQ с предрасчётом эмбеддингов и семантическим поиском."""

    def __init__(self, data_dir: Path, embedder: BaseEmbedder | None = None) -> None:
        self._data_dir = data_dir
        self._faq_path = data_dir / "faq.json"
        self._cache_path = data_dir / "faq_embeddings.json"
        self._embedder = embedder or HashEmbedder()
        self._entries: list[dict[str, Any]] = []
        self._vectors: list[list[float]] = []
        self._load_faq()
        self._load_or_build_vectors()

    def _load_faq(self) -> None:
        with open(self._faq_path, encoding="utf-8") as f:
            self._entries = json.load(f)

    @staticmethod
    def _entry_text(entry: dict[str, Any]) -> str:
        return " ".join(
            [
                entry.get("title", ""),
                entry.get("text", ""),
                " ".join(entry.get("keywords", [])),
            ]
        )

    @staticmethod
    def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
        dot = sum(a * b for a, b in zip(vec_a, vec_b))
        norm_a = math.sqrt(sum(a * a for a in vec_a))
        norm_b = math.sqrt(sum(b * b for b in vec_b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)

    def _load_or_build_vectors(self) -> None:
        provider = self._embedder.name
        if self._cache_path.exists():
            with open(self._cache_path, encoding="utf-8") as f:
                cache = json.load(f)
            if (
                cache.get("provider") == provider
                and cache.get("faq_count") == len(self._entries)
                and len(cache.get("vectors", [])) == len(self._entries)
            ):
                self._vectors = cache["vectors"]
                logger.info("FAQ embeddings loaded from cache (%s)", provider)
                return

        texts = [self._entry_text(e) for e in self._entries]
        logger.info("Building FAQ embeddings via %s (%d items)", provider, len(texts))
        self._vectors = self._embedder.embed_documents(texts)
        self._save_cache(provider)

    def _save_cache(self, provider: str) -> None:
        self._cache_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._cache_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "provider": provider,
                    "faq_count": len(self._entries),
                    "vectors": self._vectors,
                },
                f,
                ensure_ascii=False,
            )

    def search(self, query: str, top_k: int = 3) -> dict[str, Any]:
        """Поиск релевантных ответов в FAQ по косинусной близости эмбеддингов."""
        query = query.strip()
        if not query:
            raise ValueError("Поисковый запрос не может быть пустым")

        query_vec = self._embedder.embed_query(query)
        results: list[dict[str, Any]] = []

        for entry, doc_vec in zip(self._entries, self._vectors):
            score = self._cosine_similarity(query_vec, doc_vec)
            for kw in entry.get("keywords", []):
                if kw.lower() in query.lower():
                    score += 0.05

            results.append(
                {
                    "id": entry["id"],
                    "title": entry["title"],
                    "text": entry["text"],
                    "score": round(score, 3),
                }
            )

        results.sort(key=lambda x: x["score"], reverse=True)
        min_score = 0.05
        passages = [r for r in results[:top_k] if r["score"] >= min_score]

        if not passages:
            return {
                "passages": [],
                "message": "По вашему запросу ничего не найдено. Уточните вопрос или обратитесь в абонентский отдел.",
            }

        return {
            "passages": passages,
            "message": f"Найдено записей: {len(passages)}",
            "search_mode": f"embeddings:{self._embedder.name}",
        }
