"""
Reranker 单元测试

测试 LLM-free 重排器的章节加权、关键词覆盖、长度惩罚等特征。
"""

import pytest
from app.tools.rag.reranker import (
    RerankerTool,
    _classify_section,
    _calculate_keyword_overlap,
    _calculate_length_bonus,
    _calculate_title_match,
    _extract_keywords,
)

SAMPLE_CANDIDATES = [
    {
        "chunk_id": "c1",
        "text": "introduction to fault diagnosis systems for belt conveyors",
        "score": 0.8,
        "section_title": "Introduction",
        "retrieval_sources": ["dense"],
    },
    {
        "chunk_id": "c2",
        "text": "MSAL-CNN multi-scale attention CNN architecture for fault diagnosis with DAS data",
        "score": 0.75,
        "section_title": "Method",
        "retrieval_sources": ["dense", "bm25"],
    },
    {
        "chunk_id": "c3",
        "text": "experimental results show 98.93% accuracy outperforming SVM and other baseline methods",
        "score": 0.7,
        "section_title": "Experiment",
        "retrieval_sources": ["bm25"],
    },
    {
        "chunk_id": "c4",
        "text": "short text",
        "score": 0.6,
        "section_title": "Abstract",
        "retrieval_sources": ["dense"],
    },
    {
        "chunk_id": "c5",
        "text": "This work was supported by National Science Foundation grant NSF-12345. The authors thank...",
        "score": 0.5,
        "section_title": "References",
        "retrieval_sources": ["dense"],
    },
]


@pytest.fixture
def reranker():
    return RerankerTool()


class TestSectionClassification:
    """章节分类测试。"""

    def test_high_weight_method(self):
        assert _classify_section("Method") == "high"
        assert _classify_section("Methods") == "high"
        assert _classify_section("Proposed Method") == "high"

    def test_high_weight_experiment(self):
        assert _classify_section("Experiment") == "high"
        assert _classify_section("Results") == "high"
        assert _classify_section("实验结果") == "high"

    def test_low_weight_reference(self):
        assert _classify_section("References") == "low"
        assert _classify_section("参考文献") == "low"
        assert _classify_section("Bibliography") == "low"

    def test_medium_weight(self):
        assert _classify_section("Introduction") == "medium"
        assert _classify_section("Conclusion") == "medium"
        assert _classify_section("Unknown Section") == "medium"

    def test_empty_title(self):
        assert _classify_section("") == "medium"
        assert _classify_section(None) == "medium"


class TestKeywordOverlap:
    """关键词覆盖率测试。"""

    def test_full_match(self):
        keywords = {"fault", "diagnosis"}
        overlap = _calculate_keyword_overlap(keywords, "fault diagnosis system")
        assert overlap == 1.0

    def test_partial_match(self):
        keywords = {"fault", "diagnosis", "attention"}
        overlap = _calculate_keyword_overlap(keywords, "fault diagnosis system")
        assert overlap == 2 / 3

    def test_no_match(self):
        keywords = {"xyz", "abc"}
        overlap = _calculate_keyword_overlap(keywords, "fault diagnosis")
        assert overlap == 0.0

    def test_empty_keywords(self):
        assert _calculate_keyword_overlap(set(), "any text") == 0.0


class TestLengthBonus:
    """长度奖励/惩罚测试。"""

    def test_optimal_length(self):
        """300-2000 字符长度的文本应获得正奖励。"""
        text = "x" * 1000
        bonus = _calculate_length_bonus(text)
        assert bonus > 0

    def test_too_short_penalty(self):
        """太短的文本应被惩罚。"""
        text = "short"
        bonus = _calculate_length_bonus(text)
        assert bonus < 0

    def test_too_long_penalty(self):
        """太长的文本应有轻微惩罚。"""
        text = "x" * 4000
        bonus = _calculate_length_bonus(text)
        assert bonus < 0

    def test_optimal_center(self):
        """最优长度中心点获得最大奖励。"""
        center = 1150  # (300+2000)/2
        text = "x" * center
        bonus_center = _calculate_length_bonus(text)

        text_edge = "x" * 300
        bonus_edge = _calculate_length_bonus(text_edge)

        assert bonus_center > bonus_edge


class TestTitleMatch:
    """标题匹配测试。"""

    def test_direct_match(self):
        keywords = {"method", "cnn"}
        bonus = _calculate_title_match(keywords, "Proposed Method: MSAL-CNN")
        assert bonus > 0

    def test_no_match(self):
        keywords = {"fault", "diagnosis"}
        bonus = _calculate_title_match(keywords, "Introduction")
        assert bonus == 0.0

    def test_empty_inputs(self):
        assert _calculate_title_match(set(), "Method") == 0.0
        assert _calculate_title_match({"fault"}, "") == 0.0


class TestKeywordExtraction:
    """关键词提取测试。"""

    def test_chinese_words(self):
        kw = _extract_keywords("带式输送机故障诊断方法")
        assert len(kw) > 0
        # 至少能提取 2-4 字的中文词组
        assert any(len(k) >= 2 for k in kw)

    def test_english_words(self):
        kw = _extract_keywords("MSAL-CNN accuracy 98.93 fault diagnosis")
        assert "msal" in kw
        assert "cnn" in kw
        assert "accuracy" in kw
        assert "fault" in kw
        assert "diagnosis" in kw


class TestRerankerTool:
    """重排工具集成测试。"""

    def test_basic_rerank(self, reranker):
        """基本重排成功。"""
        result = reranker.run(
            query="故障诊断方法 accuracy",
            candidates=SAMPLE_CANDIDATES,
            top_n=3,
        )
        assert result.success
        assert len(result.data["results"]) <= 3
        for r in result.data["results"]:
            assert "rerank_score" in r
            assert "score_detail" in r
            detail = r["score_detail"]
            assert "retrieval_score" in detail
            assert "section_bonus" in detail
            assert "keyword_overlap" in detail
            assert "length_bonus" in detail
            assert "title_bonus" in detail
            assert "is_tech_query" in detail

    def test_tech_query_section_boost(self, reranker):
        """技术查询应对 technical sections 有加分。"""
        result = reranker.run(
            query="实验效果 accuracy 方法",
            candidates=SAMPLE_CANDIDATES,
            top_n=5,
        )
        assert result.success
        for r in result.data["results"]:
            assert r["score_detail"]["is_tech_query"] is True

    def test_score_descending(self, reranker):
        """重排结果应按 rerank_score 降序。"""
        result = reranker.run(
            query="fault diagnosis method",
            candidates=SAMPLE_CANDIDATES,
            top_n=5,
        )
        scores = [r["rerank_score"] for r in result.data["results"]]
        for i in range(len(scores) - 1):
            assert scores[i] >= scores[i + 1]

    def test_empty_candidates(self, reranker):
        """空候选列表返回空结果。"""
        result = reranker.run(
            query="test",
            candidates=[],
            top_n=5,
        )
        assert result.success
        assert result.data["results"] == []

    def test_top_n_larger_than_candidates(self, reranker):
        """top_n 大于候选数时返回全部。"""
        result = reranker.run(
            query="fault diagnosis",
            candidates=SAMPLE_CANDIDATES,
            top_n=100,
        )
        assert result.success
        assert result.data["total"] <= len(SAMPLE_CANDIDATES)

    def test_rerank_changes_order(self, reranker):
        """重排可能改变原始顺序（method/experiment 应被提升）。"""
        result = reranker.run(
            query="方法 architecture experiment 实验",
            candidates=SAMPLE_CANDIDATES,
            top_n=5,
        )
        results = result.data["results"]
        # c2 (Method) 或 c3 (Experiment) 应排在 c5 (References) 之前
        top_ids = [r["chunk_id"] for r in results]
        c2_pos = top_ids.index("c2") if "c2" in top_ids else 999
        c5_pos = top_ids.index("c5") if "c5" in top_ids else -1
        if c2_pos < 999 and c5_pos >= 0:
            assert c2_pos < c5_pos, "Method chunk should rank above References"

    def test_no_over_intervention_top1(self, reranker):
        """dense top1 明显领先时不能被 reranker 推下去。"""
        # c_winner 分数远超其他，且是 References（低权重章节）
        candidates = [
            {"chunk_id": "winner", "score": 0.99, "text": "x" * 800,
             "section_title": "References", "retrieval_sources": ["dense"]},
            {"chunk_id": "challenger", "score": 0.50, "text": "x" * 800,
             "section_title": "Method", "retrieval_sources": ["dense"]},
            {"chunk_id": "third", "score": 0.48, "text": "x" * 800,
             "section_title": "Experiment", "retrieval_sources": ["dense"]},
        ]
        result = reranker.run(query="test", candidates=candidates, top_n=3)
        results = result.data["results"]
        # winner 必须仍然是第一
        assert results[0]["chunk_id"] == "winner", (
            f"Top1 不应被推下去，实际 first={results[0]['chunk_id']} "
            f"score={results[0]['rerank_score']:.4f}"
        )

    def test_bonus_capped_at_30_percent(self, reranker):
        """验证 bonus 不超过 retrieval_score 的 30%。"""
        candidates = [
            {"chunk_id": "c1", "score": 1.0, "text": "method architecture experiment",
             "section_title": "Method", "retrieval_sources": ["dense"]},
        ]
        result = reranker.run(
            query="method architecture experiment 方法 实验 模型",
            candidates=candidates, top_n=3,
        )
        r = result.data["results"][0]
        detail = r["score_detail"]
        total_bonus = detail["total_bonus"]
        retrieval = detail["retrieval_score"]
        # bonus 不能超过 retrieval 的 30%
        assert total_bonus <= 0.30 * retrieval + 0.001, (
            f"bonus={total_bonus:.4f} exceeds 30% of retrieval={retrieval:.4f}"
        )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
