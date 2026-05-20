"""Детерминированные эмбеддинги без API (тесты и офлайн-режим)."""

from __future__ import annotations

import hashlib
import math

from src.embeddings.base import BaseEmbedder

_DIM = 64


def _text_to_vector(text: str) -> list[float]:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    vec = [digest[i % len(digest)] / 255.0 for i in range(_DIM)]
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0:
        return vec
    return [v / norm for v in vec]


class HashEmbedder(BaseEmbedder):
    """Псевдо-эмбеддинги по SHA-256 (косинусная близость коррелирует с лексикой)."""

    @property
    def name(self) -> str:
        return "hash"

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [_text_to_vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return _text_to_vector(text)
