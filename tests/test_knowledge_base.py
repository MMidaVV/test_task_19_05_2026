"""Тесты RAG (эмбеддинги + cosine)."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.embeddings.hash_embedder import HashEmbedder
from src.services.knowledge_base import KnowledgeBaseService


@pytest.fixture
def kb(data_dir: Path) -> KnowledgeBaseService:
    return KnowledgeBaseService(data_dir, embedder=HashEmbedder())


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    import shutil

    src = Path(__file__).resolve().parent.parent / "data"
    dest = tmp_path / "data"
    shutil.copytree(src, dest)
    return dest


class TestKnowledgeBaseRAG:
    def test_search_returns_passages(self, kb: KnowledgeBaseService) -> None:
        result = kb.search("как передать показания счётчиков")
        assert result["passages"]
        assert any("faq-002" in p["id"] for p in result["passages"])
        assert "embeddings:hash" in result.get("search_mode", "")

    def test_empty_query_raises(self, kb: KnowledgeBaseService) -> None:
        with pytest.raises(ValueError, match="пустым"):
            kb.search("   ")

    def test_faq_has_8_items(self, kb: KnowledgeBaseService) -> None:
        assert len(kb._entries) == 8  # noqa: SLF001
