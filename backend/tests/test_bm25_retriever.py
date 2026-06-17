"""
BM25 Retriever 单元测试

测试 BM25 检索的索引构建、查询、边界情况。
"""

import pytest
from app.tools.rag.bm25_retriever import (
    BM25RetrieverTool,
    _tokenize,
)

SAMPLE_CHUNKS = [
    {
        "chunk_id": "c1",
        "text": "带式输送机故障诊断方法研究",
        "section_title": "Introduction",
        "page_start": 1,
    },
    {
        "chunk_id": "c2",
        "text": "提出 MSAL-CNN 多尺度注意力卷积神经网络用于故障诊断",
        "section_title": "Method",
        "page_start": 2,
    },
    {
        "chunk_id": "c3",
        "text": "DAS 分布式声学传感数据转换为灰度图像",
        "section_title": "Data Processing",
        "page_start": 2,
    },
    {
        "chunk_id": "c4",
        "text": "实验结果表明准确率达到 98.93%，优于 SVM 基准方法",
        "section_title": "Experiment",
        "page_start": 4,
    },
    {
        "chunk_id": "c5",
        "text": "未来工作将探索多模态融合和实时诊断系统",
        "section_title": "Conclusion",
        "page_start": 6,
    },
]


@pytest.fixture
def bm25_tool():
    return BM25RetrieverTool()


class TestTokenize:
    """分词测试。"""

    def test_simple_chinese(self):
        tokens = _tokenize("带式输送机故障诊断方法")
        assert len(tokens) > 0
        # 验证提取了有意义的 token（中文单字或英文词）
        assert all(isinstance(t, str) and len(t) >= 1 for t in tokens)

    def test_mixed_cn_en(self):
        tokens = _tokenize("MSAL-CNN 多尺度注意力")
        assert "msal" in tokens
        assert "cnn" in tokens
        assert len(tokens) > 2

    def test_numbers(self):
        tokens = _tokenize("准确率 98.93% 优于 SVM")
        assert "98" in tokens or "93" in tokens
        assert "svm" in tokens


class TestBM25Retrieve:
    """BM25 检索测试。"""

    def test_basic_retrieve(self, bm25_tool):
        """基本检索：query 匹配相关 chunk。"""
        result = bm25_tool.run(
            query="故障诊断",
            chunks=SAMPLE_CHUNKS,
            top_n=3,
        )
        assert result.success
        assert len(result.data["results"]) > 0
        assert result.data["source"] == "bm25"

    def test_english_query(self, bm25_tool):
        """英文关键词查询。"""
        result = bm25_tool.run(
            query="MSAL-CNN accuracy",
            chunks=SAMPLE_CHUNKS,
            top_n=3,
        )
        assert result.success
        results = result.data["results"]
        # c2 (MSAL-CNN) 应该排前面
        top_ids = [r["chunk_id"] for r in results]
        assert "c2" in top_ids or "c4" in top_ids

    def test_empty_corpus(self, bm25_tool):
        """空语料库返回空结果。"""
        result = bm25_tool.run(
            query="故障",
            chunks=[],
            top_n=5,
        )
        assert result.success
        assert result.data["results"] == []
        assert result.data["total"] == 0

    def test_top_n_larger_than_corpus(self, bm25_tool):
        """top_n 大于语料库时返回所有结果。"""
        result = bm25_tool.run(
            query="DAS 灰度图像",
            chunks=SAMPLE_CHUNKS,
            top_n=100,
        )
        assert result.success
        # 应该返回不超过语料库大小的结果
        assert result.data["total"] <= len(SAMPLE_CHUNKS)

    def test_zero_score_filtered(self, bm25_tool):
        """零分结果应被过滤。"""
        result = bm25_tool.run(
            query="完全无关的词组 xyzabc",
            chunks=SAMPLE_CHUNKS,
            top_n=5,
        )
        assert result.success
        # 不相关的查询可能返回 0 结果
        all_nonzero = all(r["score"] > 0 for r in result.data["results"])
        assert all_nonzero or result.data["total"] == 0

    def test_result_structure(self, bm25_tool):
        """验证返回结构包含必要字段。"""
        result = bm25_tool.run(
            query="故障诊断",
            chunks=SAMPLE_CHUNKS,
            top_n=3,
        )
        assert result.success
        for r in result.data["results"]:
            assert "chunk_id" in r
            assert "score" in r
            assert "source" in r
            assert r["source"] == "bm25"
            assert "text" in r
            assert "section_title" in r

    def test_score_descending(self, bm25_tool):
        """验证结果按分数降序排列。"""
        result = bm25_tool.run(
            query="故障诊断 DAS",
            chunks=SAMPLE_CHUNKS,
            top_n=5,
        )
        assert result.success
        scores = [r["score"] for r in result.data["results"]]
        for i in range(len(scores) - 1):
            assert scores[i] >= scores[i + 1], f"scores not descending at {i}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
