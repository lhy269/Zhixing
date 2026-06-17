"""
Section Routing Service (规则型)

根据 query 类型推荐优先检索的章节，生成 section_title 过滤条件。
不调 LLM，纯规则匹配。
"""

import logging
from typing import List, Optional, Set

logger = logging.getLogger(__name__)

# 章节 → 查询意图映射
METHOD_SECTIONS = {
    "method", "methods", "methodology", "proposed method", "approach",
    "architecture", "model", "design", "implementation",
    "方法", "方案", "架构", "模型设计",
}

EXPERIMENT_SECTIONS = {
    "experiment", "experiments", "experimental", "results", "result",
    "evaluation", "performance", "comparison",
    "实验", "结果", "评估", "对比", "性能",
}

BACKGROUND_SECTIONS = {
    "introduction", "background", "related work", "abstract",
    "overview", "引言", "背景", "相关工作", "摘要",
}

CONTRIBUTION_SECTIONS = {
    "conclusion", "discussion", "contribution", "future work",
    "结论", "讨论", "贡献", "未来工作",
}

# 查询关键词 → 优先章节
METHOD_QUERY_KW = {
    "method", "architecture", "model", "algorithm", "approach",
    "propose", "design", "implement", "framework", "network",
    "方法", "架构", "模型", "算法", "设计", "提出", "实现",
}

EXPERIMENT_QUERY_KW = {
    "experiment", "result", "accuracy", "precision", "recall",
    "performance", "evaluation", "comparison", "benchmark",
    "实验", "结果", "准确率", "精度", "性能", "评估", "对比",
}

CONCEPT_QUERY_KW = {
    "problem", "background", "related", "survey", "overview",
    "contribution", "limitation", "future", "challenge",
    "问题", "背景", "综述", "贡献", "局限", "挑战",
}


class SectionRoutingService:
    """
    规则型 Section Routing。

    根据 query 关键词匹配，返回优先检索的 section 列表和排除列表。
    """

    @staticmethod
    def _match_keywords(query: str, keyword_set: Set[str]) -> int:
        q = query.lower()
        return sum(1 for kw in keyword_set if kw in q)

    def route(self, query: str) -> dict:
        """
        根据 query 返回推荐的 section 过滤建议。

        Returns:
            {
                "prefer_sections": list[str] | None,   # 优先检索的 section_title 关键词
                "exclude_sections": list[str] | None,  # 排除的 section_title 关键词
                "intent": str,                          # method/experiment/concept/general
            }
        """
        method_score = self._match_keywords(query, METHOD_QUERY_KW)
        experiment_score = self._match_keywords(query, EXPERIMENT_QUERY_KW)
        concept_score = self._match_keywords(query, CONCEPT_QUERY_KW)

        # 无明确意图 → 不限制
        if max(method_score, experiment_score, concept_score) < 2:
            return {
                "prefer_sections": None,
                "exclude_sections": None,
                "intent": "general",
            }

        prefer = set()
        exclude = set()

        if method_score >= experiment_score and method_score >= concept_score:
            prefer.update(METHOD_SECTIONS)
            exclude.update(BACKGROUND_SECTIONS)
            intent = "method"
        elif experiment_score >= method_score and experiment_score >= concept_score:
            prefer.update(EXPERIMENT_SECTIONS)
            exclude.update(BACKGROUND_SECTIONS)
            intent = "experiment"
        else:
            prefer.update(CONTRIBUTION_SECTIONS)
            prefer.update(BACKGROUND_SECTIONS)
            intent = "concept"

        logger.debug(
            f"Section routing: query='{query[:50]}', intent={intent}, "
            f"method={method_score}, exp={experiment_score}, concept={concept_score}"
        )

        return {
            "prefer_sections": list(prefer) if prefer else None,
            "exclude_sections": list(exclude) if exclude else None,
            "intent": intent,
        }

    def filter_chunks(
        self,
        chunks: List[dict],
        prefer_sections: Optional[List[str]] = None,
        exclude_sections: Optional[List[str]] = None,
        boost_prefer: bool = True,
    ) -> List[dict]:
        """
        对 chunk 列表应用 section 过滤。

        如果启用 boost_prefer：prefer 章节的 chunk score +5%，
        exclude 章节的 chunk 被剔除（除非 prefer 也为空）。
        """
        if not prefer_sections and not exclude_sections:
            return chunks

        filtered = []
        for chunk in chunks:
            section = (chunk.get("section_title") or "").lower()

            # 优先章节匹配
            if prefer_sections and any(kw in section for kw in prefer_sections):
                if boost_prefer:
                    chunk = dict(chunk)
                    chunk["score"] = chunk.get("score", 0) * 1.05
                filtered.append(chunk)
                continue

            # 排除章节
            if exclude_sections and any(kw in section for kw in exclude_sections):
                continue

            filtered.append(chunk)

        return filtered
