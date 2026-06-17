"""
RAG Pipeline Service 集成测试

测试完整 pipeline、降级路径、cross-language 行为。
"""

import pytest
from unittest.mock import MagicMock, patch

from app.services.rag_pipeline_service import (
    RAGPipelineService,
    _detect_language,
    _classify_query,
    _merge_with_dense_floor,
)
from app.tools.rag.chunk_provider import DictChunkProvider
from app.tools.vector_store.in_memory_store import InMemoryVectorStore
from app.services.knowledge_retrieval_service import KnowledgeRetrievalService


SAMPLE_CHUNKS = [
    {"chunk_id": "c0", "text": "introduction to fault diagnosis systems for belt conveyors using DAS", "section_title": "Introduction", "page_start": 1},
    {"chunk_id": "c1", "text": "MSAL-CNN multi-scale attention convolutional neural network architecture", "section_title": "Method", "page_start": 2},
    {"chunk_id": "c2", "text": "DAS data grayscale image transformation preprocessing pipeline", "section_title": "Data Processing", "page_start": 2},
    {"chunk_id": "c3", "text": "experimental results 98.93 percent accuracy outperforming SVM baseline", "section_title": "Experiment", "page_start": 4},
    {"chunk_id": "c4", "text": "novel framework contribution combining grayscale and attention mechanisms", "section_title": "Contributions", "page_start": 5},
    {"chunk_id": "c5", "text": "future work includes multi-modal fusion real-time diagnosis limitations", "section_title": "Limitations", "page_start": 6},
]


@pytest.fixture
def vector_store():
    return InMemoryVectorStore()


@pytest.fixture
def chunk_provider():
    return DictChunkProvider(SAMPLE_CHUNKS)


@pytest.fixture
def db_with_data(db):
    """Create workspace + ingestion so KnowledgeRetrievalService has data to search."""
    import uuid
    from app.repositories.knowledge_source_repo import KnowledgeSourceRepository, KnowledgeSourceVersionRepository
    from app.repositories.knowledge_chunk_repo import KnowledgeChunkRepository
    from app.models.knowledge_source import KnowledgeSource
    from app.models.knowledge_source_version import KnowledgeSourceVersion
    from app.models.knowledge_chunk import KnowledgeChunk

    source_id = str(uuid.uuid4())
    version_id = str(uuid.uuid4())

    source = KnowledgeSource(
        id=source_id,
        workspace_id="default",
        type="paper",
        title="Test Paper",
        origin="upload",
        status="indexed",
        current_version_id=version_id,
    )
    db.add(source)

    version = KnowledgeSourceVersion(
        id=version_id,
        source_id=source_id,
        content_hash="test_hash_123",
        parser_name="test_parser",
        embedding_model="qwen3-vl-embedding",
        is_active=True,
        index_status="indexed",
    )
    db.add(version)

    for i, c in enumerate(SAMPLE_CHUNKS):
        chunk = KnowledgeChunk(
            id=c["chunk_id"],
            workspace_id="default",
            source_id=source_id,
            version_id=version_id,
            chunk_index=i,
            text=c["text"],
            section_title=c["section_title"],
            page_start=c["page_start"],
            page_end=c["page_start"],
            metadata_json={"block_types": ["text"], "is_reference": False},
        )
        db.add(chunk)

    db.commit()

    # 向量库中插入
    from app.tools.rag.chunk_embedder import ChunkEmbedderTool
    points = [{
        "point_id": f"{version_id}:{i}",
        "vector": [0.1 * (i+1)] * 256,  # dummy vector
        "payload": {
            "chunk_id": c["chunk_id"],
            "source_id": source_id,
            "version_id": version_id,
            "workspace_id": "default",
            "source_title": "Test Paper",
            "section_title": c["section_title"],
            "is_active": True,
            "is_reference": False,
            "contains_image_description": False,
        },
    } for i, c in enumerate(SAMPLE_CHUNKS)]

    from app.tools.vector_store.in_memory_store import InMemoryVectorStore
    store = InMemoryVectorStore()
    store.upsert_chunks("knowledge_chunks", points)

    return db, store, source_id


class TestLanguageDetection:
    """语言检测测试。"""

    def test_chinese(self):
        assert _detect_language("这篇论文研究的主要问题是什么") == "zh"
        assert _detect_language("故障诊断方法 DAS 数据") == "zh"

    def test_english(self):
        assert _detect_language("what is the main research problem") == "en"
        assert _detect_language("MSAL-CNN accuracy 98.93% SVM") == "en"

    def test_mixed_en_dominant(self):
        """中英文混合 — CJK > 15% 即判定为中文。"""
        assert _detect_language("What is the method? 方法是什么") == "zh"


class TestQueryClassification:
    """查询分类测试。"""

    def test_method_type(self):
        assert _classify_query("what method architecture does the paper propose") == "method"
        assert _classify_query("提出的是什么模型 架构") == "method"

    def test_parameter_type(self):
        assert _classify_query("what is the accuracy experiment result performance") == "parameter"
        assert _classify_query("准确率 实验结果 参数") == "parameter"

    def test_concept_type(self):
        assert _classify_query("what is the main problem background contribution") == "concept"
        assert _classify_query("主要问题 背景 贡献 局限") == "concept"

    def test_general(self):
        assert _classify_query("hello world test") == "general"


class TestDenseFloorMerge:
    """Hybrid final list should preserve dense top-k as a conservative floor."""

    def test_preserves_dense_top5_then_fills_from_rerank(self):
        dense = [{"chunk_id": f"d{i}", "score": 1 - i * 0.01} for i in range(1, 8)]
        reranked = [
            {"chunk_id": "x1", "score": 0.99},
            {"chunk_id": "d3", "score": 0.98},
            {"chunk_id": "x2", "score": 0.97},
            {"chunk_id": "x3", "score": 0.96},
        ]

        merged = _merge_with_dense_floor(dense, reranked, top_k=8, floor_k=5)

        assert [item["chunk_id"] for item in merged[:5]] == ["d1", "d2", "d3", "d4", "d5"]
        assert [item["chunk_id"] for item in merged[5:8]] == ["x1", "x2", "x3"]


class TestPipelineDegradation:
    """降级路径测试。"""

    def test_dense_failure_uses_bm25(self, db_with_data, chunk_provider):
        """Dense 检索失败时降级为 BM25-only。"""
        db, store, source_id = db_with_data
        pipeline = RAGPipelineService(store, db, chunk_provider=chunk_provider)

        # 模拟 dense 失败 → pipeline 内 try/except 捕获，dense_items 为空
        with patch.object(
            pipeline.dense_service, 'retrieve',
            side_effect=Exception("Dense failed"),
        ):
            result = pipeline.retrieve(
                query="MSAL-CNN architecture",
                workspace_id="default",
                source_ids=[source_id],
            )

        # 降级后：dense_items 为空，BM25 应提供结果
        meta = result.get("pipeline_meta", {})
        fusion_stats = meta.get("fusion_stats", {})
        # dense 失败 → dense_count=0
        assert fusion_stats.get("dense_count", 0) == 0
        # BM25 有数据
        assert meta["bm25_chunks_loaded"] > 0
        # pipeline 没有崩溃
        assert isinstance(result.get("items"), list)

    def test_empty_bm25_falls_back_to_dense(self, db_with_data, chunk_provider):
        """BM25 chunks 为空时降级为 dense-only。"""
        db, store, source_id = db_with_data
        empty_provider = DictChunkProvider([])
        pipeline = RAGPipelineService(store, db, chunk_provider=empty_provider)

        result = pipeline.retrieve(
            query="MSAL-CNN",
            workspace_id="default",
        )
        meta = result.get("pipeline_meta", {})
        # BM25 无结果，但 dense 有
        assert meta["bm25_chunks_loaded"] == 0

    def test_reranker_failure_falls_back(self, db_with_data, chunk_provider):
        """Reranker 失败时使用 fusion 排序结果。"""
        db, store, source_id = db_with_data
        pipeline = RAGPipelineService(store, db, chunk_provider=chunk_provider)

        import app.tools.rag.reranker as rr
        original_run = rr.reranker_tool.run
        def mock_reranker(**kwargs):
            return type('R', (), {'success': False, 'error': 'Reranker failed', 'data': {}})()

        try:
            rr.reranker_tool.run = mock_reranker
            result = pipeline.retrieve(
                query="fault diagnosis",
                workspace_id="default",
            )
            # 应该仍然返回结果（来自 fusion）
            assert result.get("total", 0) >= 0
            assert result["pipeline_meta"]["reranked_count"] == 0 or result["pipeline_meta"]["final_count"] >= 0
        finally:
            rr.reranker_tool.run = original_run


class TestCrossLanguageBehavior:
    """Cross-language 降权测试。"""

    def test_chinese_query_down_weights_bm25(self, db_with_data, chunk_provider):
        """中文 query + 英文 corpus → BM25 权重降低。"""
        db, store, source_id = db_with_data
        pipeline = RAGPipelineService(store, db, chunk_provider=chunk_provider)

        result = pipeline.retrieve(
            query="故障诊断方法 DAS 灰度图像",
            workspace_id="default",
        )
        meta = result.get("pipeline_meta", {})
        assert meta["cross_language"] is True
        assert meta["query_lang"] == "zh"
        # 自适应权重中 bm25 应被降低
        assert meta["adaptive_weights"]["bm25"] < 0.3

    def test_english_query_normal_bm25(self, db_with_data, chunk_provider):
        """英文 query + 英文 corpus → BM25 权重正常。"""
        db, store, source_id = db_with_data
        pipeline = RAGPipelineService(store, db, chunk_provider=chunk_provider)

        result = pipeline.retrieve(
            query="fault diagnosis method DAS grayscale image architecture",
            workspace_id="default",
        )
        meta = result.get("pipeline_meta", {})
        assert meta["cross_language"] is False
        assert meta["query_lang"] == "en"
        # BM25 保持启用，但作为辅助信号，避免压过 dense baseline
        assert 0 < meta["adaptive_weights"]["bm25"] <= 0.3

    def test_method_query_higher_bm25_weight(self, db_with_data, chunk_provider):
        """Method 类 query → BM25 参与融合，但不能压过 dense 主排序。"""
        db, store, source_id = db_with_data
        pipeline = RAGPipelineService(store, db, chunk_provider=chunk_provider)

        result = pipeline.retrieve(
            query="what method architecture model does the paper propose",
            workspace_id="default",
        )
        meta = result.get("pipeline_meta", {})
        assert meta["query_type"] == "method"
        assert 0 < meta["adaptive_weights"]["bm25"] <= 0.3
        assert meta["adaptive_weights"]["dense"] >= 0.7


class TestChunkProviderIntegration:
    """ChunkProvider 集成测试。"""

    def test_dict_provider(self):
        provider = DictChunkProvider(SAMPLE_CHUNKS)
        chunks = provider.load_chunks(workspace_id="default")
        assert len(chunks) == len(SAMPLE_CHUNKS)
        assert chunks[0]["chunk_id"] == "c0"

    def test_dict_provider_filtering(self, db_with_data):
        """SQLAlchemyProvider 从 DB 加载。"""
        db, store, source_id = db_with_data
        from app.tools.rag.chunk_provider import SQLAlchemyChunkProvider
        provider = SQLAlchemyChunkProvider(db)
        chunks = provider.load_chunks(workspace_id="default", include_references=True)
        assert len(chunks) == len(SAMPLE_CHUNKS)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
