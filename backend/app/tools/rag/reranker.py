"""
Reranker

LLM-free 重排器：在候选集上计算额外的特征分数，结合原始检索分数
进行重排。不做生成、不调 LLM。

特征：
1. section_bonus: 章节类型加权（method/experiment/results 加分）
2. keyword_overlap: query 关键词在 chunk 文本中的覆盖率
3. length_penalty: chunk 长度适中奖励，太短/太长惩罚
4. title_match: 章节标题与 query 关键词匹配加分
"""

import re
import math
import logging
from typing import List, Dict, Any, Set, Optional

from ..base import BaseTool, ToolResult

logger = logging.getLogger(__name__)

# 技术类查询关键词（触发章节加权）
TECH_KEYWORDS = {
    "方法", "模型", "算法", "架构", "实现", "设计", "训练", "优化",
    "实验", "结果", "性能", "准确率", "精度", "效果", "评估", "测试",
    "数据", "特征", "参数", "对比", "消融",
    "method", "model", "algorithm", "architecture", "experiment", "result",
    "performance", "accuracy", "evaluation",
}

# 高权重章节关键词
HIGH_WEIGHT_SECTIONS = {
    "method", "methods", "methodology", "proposed method", "approach",
    "experiment", "experiments", "experimental", "results", "result",
    "evaluation", "performance", "discussion",
    "方法", "实验", "结果", "评估", "讨论", "性能评估",
}

# 中权重章节关键词
MEDIUM_WEIGHT_SECTIONS = {
    "introduction", "related work", "background", "conclusion",
    "abstract", "overview", "architecture",
    "引言", "相关工作", "背景", "结论", "摘要", "架构",
}

# 低权重章节关键词（参考文献等）
LOW_WEIGHT_SECTIONS = {
    "reference", "references", "bibliography", "acknowledgment",
    "参考文献", "致谢",
}

# 章节权重值（轻量调整）
SECTION_WEIGHTS = {
    "high": 0.06,    # method/experiment 加分不超过 retrieval 的 6%
    "medium": 0.02,  # intro/conclusion 微调
    "low": 0.0,
}

# Chunk 长度（字符数）最优范围
OPTIMAL_CHUNK_MIN = 300
OPTIMAL_CHUNK_MAX = 2000
MAX_LENGTH_BONUS = 0.04   # 长度适中的最大奖励（不超过 retrieval 的 4%）
MAX_LENGTH_PENALTY = 0.02  # 长度不合适的最大惩罚

# 标题匹配奖励
TITLE_MATCH_BONUS = 0.04   # 不超过 retrieval 的 4%

# 关键词覆盖率奖励上限
MAX_KEYWORD_BONUS = 0.06   # 不超过 retrieval 的 6%

# ===== 防过度干预：bonus 总和上限 =====
# 所有 bonus 之和不超过 retrieval_score 的 30%
MAX_TOTAL_BONUS_RATIO = 0.30


def _extract_keywords(text: str) -> Set[str]:
    """提取文本中的关键词（中文词组 + 英文词）。"""
    keywords = set()
    # 中文 2-4 字词组
    for match in re.finditer(r'[一-鿿]{2,4}', text):
        keywords.add(match.group().lower())
    # 英文词
    for match in re.finditer(r'[a-z]{3,}', text.lower()):
        keywords.add(match.group())
    return keywords


def _classify_section(section_title: str) -> str:
    """根据章节标题判断权重类别。"""
    if not section_title:
        return "medium"
    title_lower = section_title.lower().strip()

    for kw in HIGH_WEIGHT_SECTIONS:
        if kw in title_lower:
            return "high"
    for kw in LOW_WEIGHT_SECTIONS:
        if kw in title_lower:
            return "low"
    for kw in MEDIUM_WEIGHT_SECTIONS:
        if kw in title_lower:
            return "medium"

    return "medium"


def _calculate_keyword_overlap(query_keywords: Set[str], chunk_text: str) -> float:
    """计算 query 关键词在 chunk 中的覆盖率。"""
    if not query_keywords:
        return 0.0
    chunk_lower = chunk_text.lower()
    hits = sum(1 for kw in query_keywords if kw in chunk_lower)
    return hits / len(query_keywords)


def _calculate_length_bonus(chunk_text: str) -> float:
    """计算 chunk 长度奖励/惩罚。"""
    length = len(chunk_text)
    if OPTIMAL_CHUNK_MIN <= length <= OPTIMAL_CHUNK_MAX:
        # 在最优范围内，线性插值
        center = (OPTIMAL_CHUNK_MIN + OPTIMAL_CHUNK_MAX) / 2
        dist = abs(length - center)
        half_range = (OPTIMAL_CHUNK_MAX - OPTIMAL_CHUNK_MIN) / 2
        return MAX_LENGTH_BONUS * (1 - dist / half_range)
    elif length < OPTIMAL_CHUNK_MIN:
        # 太短，线性惩罚
        return -MAX_LENGTH_PENALTY * (1 - length / OPTIMAL_CHUNK_MIN)
    else:
        # 太长，轻微惩罚
        excess = min(length - OPTIMAL_CHUNK_MAX, 2000)
        return -MAX_LENGTH_PENALTY * (excess / 2000)


def _calculate_title_match(query_keywords: Set[str], section_title: str) -> float:
    """计算章节标题与 query 关键词的匹配加分。"""
    if not section_title or not query_keywords:
        return 0.0
    title_lower = section_title.lower()
    hits = sum(1 for kw in query_keywords if kw in title_lower)
    if hits > 0:
        return min(TITLE_MATCH_BONUS, TITLE_MATCH_BONUS * hits / max(len(query_keywords), 1))
    return 0.0


class RerankerTool(BaseTool):
    """LLM-free 重排工具。

    在候选集上计算额外特征分数，结合原始检索分数进行重排。
    """

    name = "reranker"
    description = "基于章节加权、关键词覆盖、长度惩罚对候选 chunks 进行重排"
    parameters = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "查询文本",
            },
            "candidates": {
                "type": "array",
                "description": "候选 chunk 列表，每项需含 chunk_id、text、score、section_title",
                "items": {"type": "object"},
            },
            "top_n": {
                "type": "integer",
                "description": "重排后返回数量，默认 20",
            },
        },
        "required": ["query", "candidates"],
    }

    def __init__(self):
        super().__init__()

    def execute(
        self,
        query: str,
        candidates: List[Dict[str, Any]],
        top_n: int = 20,
    ) -> ToolResult:
        """
        执行重排。

        Args:
            query: 查询文本
            candidates: 候选 chunk 列表
            top_n: 返回数量

        Returns:
            ToolResult: 重排后的结果
        """
        try:
            if not candidates:
                return ToolResult(
                    success=True,
                    data={"results": [], "total": 0},
                    tool_name=self.name,
                )

            # 提取 query 关键词
            query_keywords = _extract_keywords(query)

            # 判断是否为技术类查询（触发更强的章节加权）
            is_tech_query = bool(query_keywords & TECH_KEYWORDS)

            # 对每个候选计算额外特征
            reranked = []
            for candidate in candidates:
                chunk_text = candidate.get("text", "")
                section_title = candidate.get("section_title", "")
                retrieval_score = candidate.get("score", 0.0)

                # 1. 章节加权（轻量）
                section_class = _classify_section(section_title)
                section_weight = SECTION_WEIGHTS.get(section_class, 0.02)
                # 技术查询时，高权重章节的加成翻倍
                if is_tech_query and section_class == "high":
                    section_bonus = section_weight * 1.5
                else:
                    section_bonus = section_weight

                # 2. 关键词覆盖率奖励（轻量，上限 MAX_KEYWORD_BONUS）
                keyword_overlap = _calculate_keyword_overlap(query_keywords, chunk_text)
                keyword_bonus = min(keyword_overlap * MAX_KEYWORD_BONUS, MAX_KEYWORD_BONUS)

                # 3. 长度奖励/惩罚（轻量）
                length_bonus = _calculate_length_bonus(chunk_text)

                # 4. 标题匹配（轻量）
                title_bonus = _calculate_title_match(query_keywords, section_title)

                # 5. 计算总 bonus 并限制上限
                #    保证 retrieval_score 至少占 70% 权重：
                #    rerank_score = retrieval_score + bonus
                #    其中 bonus ≤ retrieval_score × MAX_TOTAL_BONUS_RATIO
                raw_bonus = section_bonus + keyword_bonus + length_bonus + title_bonus
                max_bonus = retrieval_score * MAX_TOTAL_BONUS_RATIO
                total_bonus = min(raw_bonus, max_bonus) if retrieval_score > 0 else raw_bonus

                # 最终重排分数
                rerank_score = retrieval_score + total_bonus

                reranked.append({
                    "chunk_id": candidate.get("chunk_id", ""),
                    "text": chunk_text,
                    "page_start": candidate.get("page_start"),
                    "page_end": candidate.get("page_end"),
                    "section_title": section_title,
                    "retrieval_sources": candidate.get("retrieval_sources", []),
                    "rerank_score": round(rerank_score, 6),
                    "score_detail": {
                        "retrieval_score": round(retrieval_score, 6),
                        "section_bonus": round(section_bonus, 4),
                        "keyword_overlap": round(keyword_overlap, 4),
                        "keyword_bonus": round(keyword_bonus, 4),
                        "length_bonus": round(length_bonus, 4),
                        "title_bonus": round(title_bonus, 4),
                        "raw_bonus": round(raw_bonus, 4),
                        "total_bonus": round(total_bonus, 4),
                        "bonus_capped": raw_bonus > total_bonus,
                        "bonus_ratio": round(total_bonus / retrieval_score, 4) if retrieval_score > 0 else 0,
                        "is_tech_query": is_tech_query,
                    },
                })

            # 按 rerank_score 降序排列
            reranked.sort(key=lambda x: x["rerank_score"], reverse=True)
            final_results = reranked[:top_n]

            logger.debug(
                f"Rerank 完成: candidates={len(candidates)}, "
                f"final={len(final_results)}, is_tech_query={is_tech_query}"
            )

            return ToolResult(
                success=True,
                data={
                    "results": final_results,
                    "total": len(final_results),
                },
                tool_name=self.name,
            )

        except Exception as e:
            logger.error(f"Rerank 失败: {e}")
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )


# 创建全局实例
reranker_tool = RerankerTool()
