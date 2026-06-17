"""
Hybrid Retriever 单元测试

测试 dense+BM25 分数的融合、归一化、去重合并逻辑。
"""

import pytest
from app.tools.rag.hybrid_retriever import (
    HybridRetrieverTool,
    _min_max_scores,
    _dedup_and_merge,
)

SAMPLE_DENSE_RESULTS = [
    {"chunk_id": "c1", "score": 0.90, "text": "...", "section_title": "Intro"},
    {"chunk_id": "c2", "score": 0.85, "text": "...", "section_title": "Method"},
    {"chunk_id": "c3", "score": 0.70, "text": "...", "section_title": "Data"},
    {"chunk_id": "c4", "score": 0.60, "text": "...", "section_title": "Exp"},
    {"chunk_id": "c5", "score": 0.50, "text": "...", "section_title": "Conc"},
]

SAMPLE_BM25_RESULTS = [
    {"chunk_id": "c2", "score": 12.5, "text": "...", "section_title": "Method"},
    {"chunk_id": "c4", "score": 8.0, "text": "...", "section_title": "Exp"},
    {"chunk_id": "c6", "score": 6.0, "text": "...", "section_title": "Discussion"},
]

SAMPLE_CHUNKS_FOR_BM25 = [
    {"chunk_id": "c1", "text": "introduction text", "section_title": "Intro"},
    {"chunk_id": "c2", "text": "method MSAL-CNN architecture", "section_title": "Method"},
    {"chunk_id": "c3", "text": "data processing DAS grayscale", "section_title": "Data"},
    {"chunk_id": "c4", "text": "experiment 98.93 accuracy", "section_title": "Exp"},
    {"chunk_id": "c5", "text": "conclusion future work", "section_title": "Conc"},
    {"chunk_id": "c6", "text": "discussion limitation", "section_title": "Discussion"},
]


@pytest.fixture
def hybrid_tool():
    return HybridRetrieverTool()


class TestMinMaxNormalization:
    """分数归一化测试。"""

    def test_normalizes_to_0_1(self):
        """验证归一化后分数在 [0, 1] 范围内。"""
        results = [{"score": 10}, {"score": 20}, {"score": 30}]
        normed = _min_max_scores(results)
        assert normed[0]["score"] == 0.0
        assert normed[1]["score"] == 0.5
        assert normed[2]["score"] == 1.0

    def test_all_same_scores(self):
        """全部分数相同时全部设为 1.0。"""
        results = [{"score": 5}, {"score": 5}, {"score": 5}]
        normed = _min_max_scores(results)
        for r in normed:
            assert r["score"] == 1.0

    def test_single_result(self):
        """单个结果归一化。"""
        results = [{"score": 100}]
        normed = _min_max_scores(results)
        assert normed[0]["score"] == 1.0

    def test_empty_results(self):
        """空列表归一化。"""
        assert _min_max_scores([]) == []

    def test_original_keys_preserved(self):
        """归一化不改变其他字段。"""
        results = [{"chunk_id": "c1", "score": 10, "text": "hello"}]
        normed = _min_max_scores(results)
        assert normed[0]["chunk_id"] == "c1"
        assert normed[0]["text"] == "hello"
        assert normed[0]["score"] == 1.0


class TestDedupAndMerge:
    """去重合并测试。"""

    def test_merge_combines_scores(self):
        """同一 chunk 出现在两种结果中，分数应合并。"""
        dense = [{"chunk_id": "c1", "score": 0.8, "text": "t1"}]
        bm25 = [{"chunk_id": "c1", "score": 0.6, "text": "t1"}]
        merged = _dedup_and_merge(dense, bm25, dense_weight=0.6, bm25_weight=0.4)
        assert len(merged) == 1
        assert merged[0]["chunk_id"] == "c1"
        assert merged[0]["retrieval_sources"] == ["dense", "bm25"]
        # final = 0.6*0.8 + 0.4*0.6 = 0.48 + 0.24 = 0.72
        assert abs(merged[0]["score"] - 0.72) < 0.001

    def test_unique_chunks_from_both(self):
        """各自独有的 chunk 保留。"""
        dense = [{"chunk_id": "c1", "score": 0.9, "text": "t1"}]
        bm25 = [{"chunk_id": "c2", "score": 0.7, "text": "t2"}]
        merged = _dedup_and_merge(dense, bm25)
        assert len(merged) == 2
        sources_map = {m["chunk_id"]: m["retrieval_sources"] for m in merged}
        assert sources_map["c1"] == ["dense"]
        assert sources_map["c2"] == ["bm25"]

    def test_dense_only_weight(self):
        """只有 dense 结果时，分数由 dense 决定。"""
        dense = [{"chunk_id": "c1", "score": 0.8}]
        merged = _dedup_and_merge(dense, [], dense_weight=0.6, bm25_weight=0.4)
        assert merged[0]["score"] == 0.6 * 0.8

    def test_bm25_only_weight(self):
        """只有 BM25 结果时，分数由 BM25 决定。"""
        bm25 = [{"chunk_id": "c1", "score": 0.8}]
        merged = _dedup_and_merge([], bm25, dense_weight=0.6, bm25_weight=0.4)
        assert merged[0]["score"] == 0.4 * 0.8

    def test_result_sorted_by_score(self):
        """结果按融合分数降序排列。"""
        merged = _dedup_and_merge(SAMPLE_DENSE_RESULTS, SAMPLE_BM25_RESULTS)
        scores = [m["score"] for m in merged]
        for i in range(len(scores) - 1):
            assert scores[i] >= scores[i + 1]

    def test_empty_inputs(self):
        """两个空输入返回空。"""
        merged = _dedup_and_merge([], [])
        assert merged == []

    def test_skip_empty_chunk_id(self):
        """跳过 chunk_id 为空的项。"""
        dense = [{"chunk_id": "", "score": 0.8}, {"chunk_id": "c1", "score": 0.9}]
        merged = _dedup_and_merge(dense, [])
        assert len(merged) == 1
        assert merged[0]["chunk_id"] == "c1"


class TestHybridRetrieverTool:
    """混合检索工具集成测试。"""

    def test_successful_hybrid(self, hybrid_tool):
        """基本混合检索成功。"""
        result = hybrid_tool.run(
            query="MSAL-CNN accuracy 98.93",
            chunks=SAMPLE_CHUNKS_FOR_BM25,
            dense_results=SAMPLE_DENSE_RESULTS,
            top_n=5,
        )
        assert result.success
        data = result.data
        assert data["source"] == "hybrid"
        assert data["total"] > 0
        assert "fusion_stats" in data
        assert data["fusion_stats"]["dense_count"] == len(SAMPLE_DENSE_RESULTS)
        assert data["fusion_stats"]["bm25_count"] > 0

    def test_empty_dense_fallback(self, hybrid_tool):
        """dense 为空时只靠 BM25。"""
        result = hybrid_tool.run(
            query="MSAL-CNN accuracy DAS",
            chunks=SAMPLE_CHUNKS_FOR_BM25,
            dense_results=[],
            top_n=5,
        )
        assert result.success
        # BM25 应该能从 corpus 中找到匹配
        assert result.data["total"] > 0
        # 验证所有检索来源都是 bm25
        for r in result.data["results"]:
            assert r["retrieval_sources"] == ["bm25"]

    def test_empty_bm25_fallback(self, hybrid_tool):
        """BM25 corpus 为空时只靠 dense。"""
        result = hybrid_tool.run(
            query="test",
            chunks=[],
            dense_results=SAMPLE_DENSE_RESULTS,
            top_n=5,
        )
        assert result.success
        assert result.data["total"] > 0

    def test_retrieval_sources_present(self, hybrid_tool):
        """验证 retrieval_sources 标记存在。"""
        result = hybrid_tool.run(
            query="MSAL-CNN",
            chunks=SAMPLE_CHUNKS_FOR_BM25,
            dense_results=SAMPLE_DENSE_RESULTS,
            top_n=10,
        )
        for r in result.data["results"]:
            assert "retrieval_sources" in r
            sources = r["retrieval_sources"]
            assert isinstance(sources, list)
            assert len(sources) >= 1
            for s in sources:
                assert s in ("dense", "bm25")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
