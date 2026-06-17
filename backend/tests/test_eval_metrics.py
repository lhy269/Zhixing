"""
Eval Metric 测试

测试评测指标计算。
"""

import pytest
from app.services.eval_metric_service import EvalMetricService


def test_keyword_recall_full():
    """测试关键词召回率（全部命中）"""
    answer = "当前主要风险是数据标注进度滞后。"
    keywords = ["风险", "数据标注", "滞后"]

    recall = EvalMetricService.keyword_recall(answer, keywords)

    assert recall == 1.0


def test_keyword_recall_partial():
    """测试关键词召回率（部分命中）"""
    answer = "当前主要风险是数据标注进度滞后。"
    keywords = ["风险", "数据标注", "滞后", "模型训练"]

    recall = EvalMetricService.keyword_recall(answer, keywords)

    assert recall == 0.75


def test_keyword_recall_empty():
    """测试关键词召回率（无关键词）"""
    answer = "当前主要风险是数据标注进度滞后。"
    keywords = []

    recall = EvalMetricService.keyword_recall(answer, keywords)

    assert recall == 1.0


def test_citation_validity_all_valid():
    """测试引用有效性（全部有效）"""
    citation_map = {"answer": ["E1", "E2"]}
    evidence_pack = {
        "items": [
            {"evidence_id": "E1"},
            {"evidence_id": "E2"},
        ]
    }

    validity = EvalMetricService.citation_validity(citation_map, evidence_pack)

    assert validity == 1.0


def test_citation_validity_partial():
    """测试引用有效性（部分有效）"""
    citation_map = {"answer": ["E1", "E3"]}
    evidence_pack = {
        "items": [
            {"evidence_id": "E1"},
            {"evidence_id": "E2"},
        ]
    }

    validity = EvalMetricService.citation_validity(citation_map, evidence_pack)

    assert validity == 0.5


def test_citation_validity_empty():
    """测试引用有效性（无引用）"""
    citation_map = {}
    evidence_pack = {
        "items": [
            {"evidence_id": "E1"},
        ]
    }

    validity = EvalMetricService.citation_validity(citation_map, evidence_pack)

    assert validity == 1.0


def test_evidence_coverage_full():
    """测试证据覆盖率（全部使用）"""
    answer = "根据证据 [E1] 和 [E2]，结论是..."
    evidence_pack = {
        "items": [
            {"evidence_id": "E1"},
            {"evidence_id": "E2"},
        ]
    }

    coverage = EvalMetricService.evidence_coverage(answer, evidence_pack)

    assert coverage == 1.0


def test_evidence_coverage_partial():
    """测试证据覆盖率（部分使用）"""
    answer = "根据证据 [E1]，结论是..."
    evidence_pack = {
        "items": [
            {"evidence_id": "E1"},
            {"evidence_id": "E2"},
        ]
    }

    coverage = EvalMetricService.evidence_coverage(answer, evidence_pack)

    assert coverage == 0.5


def test_forbidden_claim_hits():
    """测试违规声明命中"""
    answer = "项目已经全部完成，没有风险。"
    forbidden = ["全部完成", "没有风险"]

    hits = EvalMetricService.forbidden_claim_hits(answer, forbidden)

    assert hits == 2


def test_forbidden_claim_no_hits():
    """测试违规声明（无命中）"""
    answer = "项目进展顺利，但仍需关注风险。"
    forbidden = ["全部完成", "没有风险"]

    hits = EvalMetricService.forbidden_claim_hits(answer, forbidden)

    assert hits == 0


def test_compute_all_metrics():
    """测试计算所有指标"""
    answer = "根据证据 [E1]，当前主要风险是数据标注进度滞后。"
    evidence_pack = {
        "items": [
            {"evidence_id": "E1"},
            {"evidence_id": "E2"},
        ]
    }
    citation_map = {"answer": ["E1"]}
    expected_keywords = ["风险", "数据标注"]
    forbidden_claims = ["全部完成"]

    metrics = EvalMetricService.compute_all_metrics(
        answer=answer,
        evidence_pack=evidence_pack,
        citation_map=citation_map,
        expected_keywords=expected_keywords,
        forbidden_claims=forbidden_claims,
    )

    assert "keyword_recall" in metrics
    assert "citation_validity" in metrics
    assert "evidence_coverage" in metrics
    assert "forbidden_claim_hits" in metrics
    assert "faithfulness" in metrics
    assert "hallucination_rate" in metrics
    assert "answer_relevance" in metrics
    assert "overall_score" in metrics

    assert metrics["keyword_recall"] == 1.0
    assert metrics["citation_validity"] == 1.0
    assert metrics["evidence_coverage"] == 0.5
    assert metrics["forbidden_claim_hits"] == 0
    assert metrics["faithfulness"] >= 0
    assert metrics["hallucination_rate"] >= 0
    assert metrics["answer_relevance"] >= 0
    assert metrics["overall_score"] > 0


def test_recall_at_k():
    """测试 Recall@K"""
    retrieved = ["doc1", "doc2", "doc3", "doc4", "doc5"]
    relevant = {"doc1", "doc3", "doc6"}

    recall = EvalMetricService.recall_at_k(retrieved, relevant, k=5)

    # 在 top-5 中命中了 doc1 和 doc3，共 2 个，总共 3 个相关文档
    assert recall == 2 / 3


def test_recall_at_k_perfect():
    """测试 Recall@K（完美召回）"""
    retrieved = ["doc1", "doc2", "doc3"]
    relevant = {"doc1", "doc2"}

    recall = EvalMetricService.recall_at_k(retrieved, relevant, k=3)

    assert recall == 1.0


def test_precision_at_k():
    """测试 Precision@K"""
    retrieved = ["doc1", "doc2", "doc3", "doc4", "doc5"]
    relevant = {"doc1", "doc3"}

    precision = EvalMetricService.precision_at_k(retrieved, relevant, k=5)

    # 在 top-5 中有 2 个相关文档
    assert precision == 2 / 5


def test_mrr():
    """测试 MRR"""
    retrieved = ["doc2", "doc1", "doc3", "doc4"]
    relevant = {"doc3"}

    mrr = EvalMetricService.mrr(retrieved, relevant)

    # 第一个相关文档 doc3 在第 3 位，MRR = 1/3
    assert abs(mrr - 1 / 3) < 0.001


def test_mrr_first_position():
    """测试 MRR（第一个就是相关文档）"""
    retrieved = ["doc1", "doc2", "doc3"]
    relevant = {"doc1"}

    mrr = EvalMetricService.mrr(retrieved, relevant)

    assert mrr == 1.0


def test_faithfulness():
    """测试 Faithfulness"""
    answer = "数据标注进度滞后，存在风险。"
    evidence_pack = {
        "items": [
            {"text": "数据标注进度比计划延迟两天，存在风险。"},
        ]
    }

    faithfulness = EvalMetricService.faithfulness(answer, evidence_pack)

    assert faithfulness >= 0.5  # 应该有较高的忠实度


def test_answer_relevance():
    """测试 Answer Relevance"""
    question = "当前主要风险是什么？"
    answer = "当前主要风险是数据标注进度滞后。"

    relevance = EvalMetricService.answer_relevance(question, answer)

    # 问题中的关键词"风险"在回答中出现
    assert relevance >= 0.5


def test_hallucination_rate():
    """测试 Hallucination Rate"""
    answer = "根据证据，数据标注进度滞后。"
    evidence_pack = {
        "items": [
            {"text": "数据标注进度比计划延迟两天。"},
        ]
    }

    hallucination = EvalMetricService.hallucination_rate(answer, evidence_pack)

    # 应该有较低的幻觉率
    assert hallucination <= 0.5


def test_compute_all_metrics_with_retrieval():
    """测试计算所有指标（包含检索指标）"""
    answer = "根据证据 [E1]，当前主要风险是数据标注进度滞后。"
    evidence_pack = {
        "items": [
            {"evidence_id": "E1", "text": "数据标注进度滞后"},
            {"evidence_id": "E2", "text": "模型训练计划"},
        ]
    }
    citation_map = {"answer": ["E1"]}
    expected_keywords = ["风险", "数据标注"]
    forbidden_claims = ["全部完成"]
    question = "当前主要风险是什么？"
    retrieved_ids = ["chunk1", "chunk2", "chunk3"]
    relevant_ids = {"chunk1", "chunk2"}

    metrics = EvalMetricService.compute_all_metrics(
        answer=answer,
        evidence_pack=evidence_pack,
        citation_map=citation_map,
        expected_keywords=expected_keywords,
        forbidden_claims=forbidden_claims,
        question=question,
        retrieved_ids=retrieved_ids,
        relevant_ids=relevant_ids,
        k=3,
    )

    assert metrics["recall_at_k"] == 1.0  # 全部命中
    assert metrics["precision_at_k"] == 2 / 3
    assert metrics["mrr"] == 1.0  # 第一个就是相关文档
    assert metrics["answer_relevance"] >= 0.5
    assert metrics["overall_score"] > 0


def test_citation_recall_full():
    """测试 Citation Recall（全部覆盖）"""
    cited_ids = ["chunk1", "chunk2"]
    relevant_ids = {"chunk1", "chunk2"}

    recall = EvalMetricService.citation_recall(cited_ids, relevant_ids)

    assert recall == 1.0


def test_citation_recall_partial():
    """测试 Citation Recall（部分覆盖）"""
    cited_ids = ["chunk1"]
    relevant_ids = {"chunk1", "chunk2", "chunk3"}

    recall = EvalMetricService.citation_recall(cited_ids, relevant_ids)

    assert recall == 1 / 3


def test_citation_recall_empty_relevant():
    """测试 Citation Recall（无相关文档）"""
    cited_ids = ["chunk1"]
    relevant_ids = set()

    recall = EvalMetricService.citation_recall(cited_ids, relevant_ids)

    assert recall == 1.0


def test_citation_recall_no_citations():
    """测试 Citation Recall（无引用但有关联文档）"""
    cited_ids = []
    relevant_ids = {"chunk1", "chunk2"}

    recall = EvalMetricService.citation_recall(cited_ids, relevant_ids)

    assert recall == 0.0


def test_compute_all_metrics_with_citation_recall():
    """测试综合指标中包含 citation_recall"""
    answer = "根据证据 [E1]，当前主要风险是数据标注进度滞后。"
    evidence_pack = {
        "items": [
            {"evidence_id": "E1", "text": "数据标注进度滞后"},
            {"evidence_id": "E2", "text": "模型训练计划"},
        ]
    }
    citation_map = {"answer": ["E1"]}
    expected_keywords = ["风险", "数据标注"]
    question = "当前主要风险是什么？"
    retrieved_ids = ["chunk1", "chunk2", "chunk3"]
    relevant_ids = {"chunk1", "chunk2"}

    # 额外调用 citation_recall
    cited_ids = ["chunk1"]
    citation_recall = EvalMetricService.citation_recall(cited_ids, relevant_ids)

    metrics = EvalMetricService.compute_all_metrics(
        answer=answer,
        evidence_pack=evidence_pack,
        citation_map=citation_map,
        expected_keywords=expected_keywords,
        question=question,
        retrieved_ids=retrieved_ids,
        relevant_ids=relevant_ids,
        k=3,
    )

    # citation_recall 独立验证
    assert citation_recall == 0.5  # cited chunk1, relevant={chunk1, chunk2}
    assert metrics["recall_at_k"] == 1.0
    assert metrics["overall_score"] > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
