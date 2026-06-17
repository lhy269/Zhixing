"""
Eval Metric Service

计算 RAG + Wiki 的评测指标。

RAG 系统常用指标分类：
1. 检索指标：衡量检索质量
   - Recall@K: 在 top-K 结果中命中了多少相关文档
   - Precision@K: 在 top-K 结果中有多少是相关的
   - MRR (Mean Reciprocal Rank): 第一个相关结果的排名倒数
   - NDCG (Normalized Discounted Cumulative Gain): 考虑排名位置的评分

2. 生成指标：衡量回答质量
   - Faithfulness: 回答是否忠实于证据
   - Answer Relevance: 回答是否与问题相关
   - Hallucination Rate: 幻觉率（无证据支持的声明比例）

3. 端到端指标：衡量整体效果
   - Keyword Recall: 关键词召回率
   - Citation Validity: 引用有效性
   - Evidence Coverage: 证据覆盖率
"""

import re
import logging
from typing import Dict, Any, List, Optional, Set
from collections import Counter

logger = logging.getLogger(__name__)


class EvalMetricService:
    """计算评测指标。"""

    @staticmethod
    def keyword_recall(answer: str, expected_keywords: List[str]) -> float:
        """
        计算关键词召回率。

        Args:
            answer: 回答文本
            expected_keywords: 期望包含的关键词列表

        Returns:
            float: 召回率 (0-1)
        """
        if not expected_keywords:
            return 1.0

        answer_lower = answer.lower()
        found = sum(1 for kw in expected_keywords if kw.lower() in answer_lower)

        return found / len(expected_keywords)

    @staticmethod
    def citation_validity(
        citation_map: Dict[str, List[str]],
        evidence_pack: Dict[str, Any],
    ) -> float:
        """
        计算引用有效性比例。

        Args:
            citation_map: 引用映射 {section_id: [evidence_id, ...]}
            evidence_pack: 证据包 {items: [{evidence_id, ...}, ...]}

        Returns:
            float: 有效引用比例 (0-1)
        """
        if not citation_map:
            return 1.0  # 没有引用也算有效

        # 获取所有有效的 evidence_id
        valid_evidence_ids = set()
        for item in evidence_pack.get("items", []):
            evidence_id = item.get("evidence_id")
            if evidence_id:
                valid_evidence_ids.add(evidence_id)

        # 统计引用
        total_citations = 0
        valid_citations = 0

        for section_id, evidence_ids in citation_map.items():
            for evidence_id in evidence_ids:
                total_citations += 1
                if evidence_id in valid_evidence_ids:
                    valid_citations += 1

        if total_citations == 0:
            return 1.0

        return valid_citations / total_citations

    @staticmethod
    def evidence_coverage(
        answer: str,
        evidence_pack: Dict[str, Any],
    ) -> float:
        """
        计算证据覆盖率。

        检查回答中使用了多少比例的证据。

        Args:
            answer: 回答文本
            evidence_pack: 证据包

        Returns:
            float: 证据覆盖率 (0-1)
        """
        items = evidence_pack.get("items", [])
        if not items:
            return 1.0

        # 提取回答中引用的 evidence_id
        citation_pattern = r'\[(E\d+)\]'
        cited_ids = set(re.findall(citation_pattern, answer))

        # 统计使用的证据
        total_evidence = len(items)
        used_evidence = sum(1 for item in items if item.get("evidence_id") in cited_ids)

        return used_evidence / total_evidence if total_evidence > 0 else 1.0

    @staticmethod
    def forbidden_claim_hits(
        answer: str,
        forbidden_claims: List[str],
    ) -> int:
        """
        计算违规声明命中数。

        Args:
            answer: 回答文本
            forbidden_claims: 禁止出现的声明列表

        Returns:
            int: 命中数量
        """
        if not forbidden_claims:
            return 0

        answer_lower = answer.lower()
        hits = sum(1 for claim in forbidden_claims if claim.lower() in answer_lower)

        return hits

    @staticmethod
    def recall_at_k(
        retrieved_ids: List[str],
        relevant_ids: Set[str],
        k: int = 10,
    ) -> float:
        """
        计算 Recall@K。

        在 top-K 检索结果中，命中了多少相关文档。

        Args:
            retrieved_ids: 检索到的文档 ID 列表（按排名排序）
            relevant_ids: 相关文档 ID 集合
            k: top-K

        Returns:
            float: Recall@K (0-1)
        """
        if not relevant_ids:
            return 1.0

        top_k_ids = set(retrieved_ids[:k])
        hits = len(top_k_ids & relevant_ids)

        return hits / len(relevant_ids)

    @staticmethod
    def precision_at_k(
        retrieved_ids: List[str],
        relevant_ids: Set[str],
        k: int = 10,
    ) -> float:
        """
        计算 Precision@K。

        在 top-K 检索结果中，有多少是相关的。

        Args:
            retrieved_ids: 检索到的文档 ID 列表（按排名排序）
            relevant_ids: 相关文档 ID 集合
            k: top-K

        Returns:
            float: Precision@K (0-1)
        """
        if k == 0:
            return 0.0

        top_k_ids = retrieved_ids[:k]
        hits = sum(1 for doc_id in top_k_ids if doc_id in relevant_ids)

        return hits / k

    @staticmethod
    def mrr(
        retrieved_ids: List[str],
        relevant_ids: Set[str],
    ) -> float:
        """
        计算 MRR (Mean Reciprocal Rank)。

        第一个相关结果的排名倒数。

        Args:
            retrieved_ids: 检索到的文档 ID 列表（按排名排序）
            relevant_ids: 相关文档 ID 集合

        Returns:
            float: MRR (0-1)
        """
        if not relevant_ids:
            return 1.0

        for i, doc_id in enumerate(retrieved_ids):
            if doc_id in relevant_ids:
                return 1.0 / (i + 1)

        return 0.0

    @staticmethod
    def citation_recall(
        cited_ids: List[str],
        relevant_ids: Set[str],
    ) -> float:
        """
        计算 Citation Recall（引用召回率）。

        答案中引用的 chunk 覆盖了多少比例的 relevant chunks。

        Args:
            cited_ids: 答案中引用的 chunk ID 列表
            relevant_ids: 相关文档 ID 集合

        Returns:
            float: Citation Recall (0-1)
        """
        if not relevant_ids:
            return 1.0

        cited_set = set(cited_ids)
        hits = len(cited_set & relevant_ids)
        return hits / len(relevant_ids)

    @staticmethod
    def faithfulness(
        answer: str,
        evidence_pack: Dict[str, Any],
    ) -> float:
        """
        计算 Faithfulness（忠实度）。

        回答中有多少内容有证据支持。

        Args:
            answer: 回答文本
            evidence_pack: 证据包

        Returns:
            float: Faithfulness (0-1)
        """
        items = evidence_pack.get("items", [])
        if not items:
            # 没有证据时，如果回答不包含具体声明，视为忠实
            return 0.5

        # 提取回答中的句子
        sentences = re.split(r'[。！？\n]', answer)
        sentences = [s.strip() for s in sentences if s.strip() and len(s.strip()) > 2]

        if not sentences:
            return 1.0

        # 合并所有证据文本
        evidence_text = " ".join(item.get("text", "") for item in items)

        # 统计有证据支持的句子
        supported_count = 0
        for sentence in sentences:
            # 检查句子是否在证据中有相关内容
            # 简化实现：检查句子中的关键短语
            # 提取 2-4 字的中文词组
            words = set()
            for i in range(len(sentence) - 1):
                for length in range(2, min(5, len(sentence) - i + 1)):
                    word = sentence[i:i+length]
                    if re.match(r'^[一-龥]+$', word):
                        words.add(word)

            # 检查是否有词组出现在证据中
            if any(word in evidence_text for word in words if len(word) >= 2):
                supported_count += 1

        return supported_count / len(sentences) if sentences else 1.0

    @staticmethod
    def answer_relevance(
        question: str,
        answer: str,
    ) -> float:
        """
        计算 Answer Relevance（回答相关性）。

        回答是否与问题相关。

        Args:
            question: 问题文本
            answer: 回答文本

        Returns:
            float: Answer Relevance (0-1)
        """
        # 提取问题中的关键词（2-4 字的中文词组）
        question_words = set()
        for i in range(len(question) - 1):
            for length in range(2, min(5, len(question) - i + 1)):
                word = question[i:i+length]
                if re.match(r'^[一-龥]+$', word):
                    question_words.add(word)

        if not question_words:
            return 1.0

        # 统计问题关键词在回答中出现的比例
        found = sum(1 for word in question_words if word in answer)

        return found / len(question_words)

    @staticmethod
    def hallucination_rate(
        answer: str,
        evidence_pack: Dict[str, Any],
    ) -> float:
        """
        计算 Hallucination Rate（幻觉率）。

        回答中无证据支持的声明比例。

        Args:
            answer: 回答文本
            evidence_pack: 证据包

        Returns:
            float: Hallucination Rate (0-1)，越低越好
        """
        faithfulness = EvalMetricService.faithfulness(answer, evidence_pack)
        return 1.0 - faithfulness

    @staticmethod
    def compute_all_metrics(
        answer: str,
        evidence_pack: Dict[str, Any],
        citation_map: Dict[str, List[str]],
        expected_keywords: Optional[List[str]] = None,
        forbidden_claims: Optional[List[str]] = None,
        question: Optional[str] = None,
        retrieved_ids: Optional[List[str]] = None,
        relevant_ids: Optional[Set[str]] = None,
        k: int = 10,
    ) -> Dict[str, Any]:
        """
        计算所有评测指标。

        Args:
            answer: 回答文本
            evidence_pack: 证据包
            citation_map: 引用映射
            expected_keywords: 期望关键词
            forbidden_claims: 禁止声明
            question: 问题文本（用于计算 answer_relevance）
            retrieved_ids: 检索到的文档 ID 列表（用于计算检索指标）
            relevant_ids: 相关文档 ID 集合（用于计算检索指标）
            k: top-K（用于计算 Recall@K, Precision@K）

        Returns:
            dict: 所有指标
        """
        # 基础指标
        metrics = {
            # 端到端指标
            "keyword_recall": EvalMetricService.keyword_recall(
                answer, expected_keywords or []
            ),
            "citation_validity": EvalMetricService.citation_validity(
                citation_map, evidence_pack
            ),
            "evidence_coverage": EvalMetricService.evidence_coverage(
                answer, evidence_pack
            ),
            "forbidden_claim_hits": EvalMetricService.forbidden_claim_hits(
                answer, forbidden_claims or []
            ),

            # 生成指标
            "faithfulness": EvalMetricService.faithfulness(answer, evidence_pack),
            "hallucination_rate": EvalMetricService.hallucination_rate(answer, evidence_pack),
        }

        # 问题相关性（如果有问题）
        if question:
            metrics["answer_relevance"] = EvalMetricService.answer_relevance(
                question, answer
            )
        else:
            metrics["answer_relevance"] = 1.0

        # 检索指标（如果有检索结果和相关文档）
        if retrieved_ids and relevant_ids:
            metrics["recall_at_k"] = EvalMetricService.recall_at_k(
                retrieved_ids, relevant_ids, k
            )
            metrics["precision_at_k"] = EvalMetricService.precision_at_k(
                retrieved_ids, relevant_ids, k
            )
            metrics["mrr"] = EvalMetricService.mrr(
                retrieved_ids, relevant_ids
            )
        else:
            metrics["recall_at_k"] = None
            metrics["precision_at_k"] = None
            metrics["mrr"] = None

        # 计算综合分数
        # 权重分配：
        # - keyword_recall: 0.15
        # - citation_validity: 0.15
        # - evidence_coverage: 0.15
        # - faithfulness: 0.20
        # - answer_relevance: 0.20
        # - forbidden_penalty: 0.15
        forbidden_penalty = min(metrics["forbidden_claim_hits"] * 0.15, 1.0)

        overall_score = (
            metrics["keyword_recall"] * 0.15
            + metrics["citation_validity"] * 0.15
            + metrics["evidence_coverage"] * 0.15
            + metrics["faithfulness"] * 0.20
            + metrics["answer_relevance"] * 0.20
            + (1 - forbidden_penalty) * 0.15
        )

        # 如果有检索指标，加入综合分数
        if metrics["recall_at_k"] is not None:
            overall_score = overall_score * 0.7 + metrics["recall_at_k"] * 0.3

        metrics["overall_score"] = overall_score

        return metrics


# 全局实例
eval_metric_service = EvalMetricService()
