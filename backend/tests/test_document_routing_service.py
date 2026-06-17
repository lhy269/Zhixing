"""
Document Routing Service 测试

测试多文档路由：摘要嵌入 → 查询选文档。
"""

import pytest
from app.services.document_routing_service import DocumentRoutingService, _build_doc_summary
from app.tools.vector_store.in_memory_store import InMemoryVectorStore


@pytest.fixture
def vector_store():
    return InMemoryVectorStore()


@pytest.fixture
def router(db, vector_store):
    return DocumentRoutingService(vector_store, db)


class TestDocSummary:
    def test_build_summary(self):
        summary = _build_doc_summary("paper", "Test Paper", "This is a long text about fault diagnosis using DAS data and grayscale images. " * 5, 35)
        assert "paper" in summary
        assert "Test Paper" in summary
        assert "35 chunks" in summary
        assert len(summary) <= 600


class TestDocumentRouting:
    def test_index_and_route(self, router, vector_store):
        """索引 2 个文档摘要，查询应命中相关文档。"""
        # 索引 doc1
        router.index_summary(
            source_id="doc1", workspace_id="default",
            source_type="paper", title="Fault Diagnosis with DAS",
            text_preview="Belt conveyors are critical. DAS data provides novel approach for fault diagnosis using grayscale images.",
            chunk_count=30,
        )
        # 索引 doc2 (不相关)
        router.index_summary(
            source_id="doc2", workspace_id="default",
            source_type="paper", title="Weather Forecasting",
            text_preview="This paper studies weather patterns and climate change prediction models.",
            chunk_count=20,
        )

        # 查询 DAS
        result = router.route("DAS fault diagnosis grayscale image", "default", top_n=2)
        assert result["source_ids"]
        assert "doc1" in result["source_ids"]
        # doc1 应在 doc2 前面
        assert result["source_ids"][0] == "doc1"

    def test_single_doc_returns_itself(self, router, vector_store):
        """单文档 workspace 返回该文档。"""
        router.index_summary(
            source_id="only_doc", workspace_id="default",
            source_type="paper", title="Test",
            text_preview="test content", chunk_count=10,
        )
        result = router.route("any query", "default", top_n=3)
        assert result["source_ids"] == ["only_doc"]

    def test_fallback_on_empty_collection(self, router):
        """空 workspace → 返回空列表，不崩溃。"""
        result = router.route("test query", "default", top_n=3)
        assert "source_ids" in result
        assert result["source_ids"] == []  # 空 workspace 返回空


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
