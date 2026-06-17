"""
Hybrid Retriever

融合 dense retrieval (embedding) 与 BM25 retrieval (关键词)，
通过加权分数融合提升召回质量。

融合策略：
    final_score = 0.6 * dense_norm + 0.4 * bm25_norm
    相同 chunk 出现时合并分数，并标记 retrieval_sources。
"""

import logging
from typing import List, Dict, Any, Optional, Set

from ..base import BaseTool, ToolResult
from .bm25_retriever import BM25RetrieverTool

logger = logging.getLogger(__name__)

# 默认融合权重
DEFAULT_DENSE_WEIGHT = 0.6
DEFAULT_BM25_WEIGHT = 0.4


def _min_max_scores(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """对结果列表中的 score 做 min-max 归一化。"""
    if not results:
        return results

    scores = [r["score"] for r in results]
    min_s = min(scores)
    max_s = max(scores)

    if max_s == min_s:
        # 所有分数相同，全部设为 1.0
        norm_val = 1.0
    else:
        norm_val = None

    normalized = []
    for r in results:
        r_copy = dict(r)
        if norm_val is not None:
            r_copy["score"] = norm_val
        else:
            r_copy["score"] = (r["score"] - min_s) / (max_s - min_s)
        normalized.append(r_copy)

    return normalized


def _dedup_and_merge(
    dense_results: List[Dict[str, Any]],
    bm25_results: List[Dict[str, Any]],
    dense_weight: float = DEFAULT_DENSE_WEIGHT,
    bm25_weight: float = DEFAULT_BM25_WEIGHT,
) -> List[Dict[str, Any]]:
    """
    合并 dense 和 BM25 结果，相同 chunk_id 合并分数。

    final_score = dense_weight * dense_norm + bm25_weight * bm25_norm
    """
    merged: Dict[str, Dict[str, Any]] = {}

    for r in dense_results:
        cid = r.get("chunk_id", "")
        if not cid:
            continue
        merged[cid] = dict(r)
        merged[cid]["retrieval_sources"] = ["dense"]
        merged[cid]["dense_score"] = r["score"]
        merged[cid]["bm25_score"] = 0.0
        merged[cid]["score"] = dense_weight * r["score"]

    for r in bm25_results:
        cid = r.get("chunk_id", "")
        if not cid:
            continue
        if cid in merged:
            # 同一个 chunk：合并分数
            merged[cid]["retrieval_sources"] = ["dense", "bm25"]
            merged[cid]["bm25_score"] = r["score"]
            merged[cid]["score"] = (
                dense_weight * merged[cid].get("dense_score", 0)
                + bm25_weight * r["score"]
            )
        else:
            merged[cid] = dict(r)
            merged[cid]["retrieval_sources"] = ["bm25"]
            merged[cid]["dense_score"] = 0.0
            merged[cid]["bm25_score"] = r["score"]
            merged[cid]["score"] = bm25_weight * r["score"]

    # 按融合分数降序排列
    sorted_results = sorted(merged.values(), key=lambda x: x["score"], reverse=True)
    return sorted_results


class HybridRetrieverTool(BaseTool):
    """混合检索工具：融合 dense + BM25 检索结果。"""

    name = "hybrid_retriever"
    description = "融合 embedding 语义检索和 BM25 关键词检索，通过加权分数融合提升召回质量"
    parameters = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "查询文本",
            },
            "chunks": {
                "type": "array",
                "description": "BM25 索引所需的 chunk 列表",
                "items": {"type": "object"},
            },
            "dense_results": {
                "type": "array",
                "description": "dense retrieval 返回的已富化结果列表",
                "items": {"type": "object"},
            },
            "top_n": {
                "type": "integer",
                "description": "融合后返回数量，默认 30",
            },
            "dense_weight": {
                "type": "number",
                "description": "dense 权重，默认 0.6",
            },
            "bm25_weight": {
                "type": "number",
                "description": "BM25 权重，默认 0.4",
            },
        },
        "required": ["query", "chunks", "dense_results"],
    }

    def __init__(self):
        super().__init__()
        self._bm25 = BM25RetrieverTool()

    def execute(
        self,
        query: str,
        chunks: List[Dict[str, Any]],
        dense_results: List[Dict[str, Any]],
        top_n: int = 30,
        dense_weight: float = DEFAULT_DENSE_WEIGHT,
        bm25_weight: float = DEFAULT_BM25_WEIGHT,
    ) -> ToolResult:
        """
        执行混合检索。

        Args:
            query: 查询文本
            chunks: BM25 索引所需的 chunk 列表
            dense_results: dense retrieval 的富化结果
            top_n: 返回数量
            dense_weight: dense 权重
            bm25_weight: BM25 权重

        Returns:
            ToolResult: 融合后的检索结果
        """
        try:
            # 1. 并行执行 BM25 检索
            bm25_result = self._bm25.execute(
                query=query,
                chunks=chunks,
                top_n=top_n,
            )
            bm25_results = bm25_result.data.get("results", []) if bm25_result.success else []

            # 2. 归一化
            dense_norm = _min_max_scores(dense_results)
            bm25_norm = _min_max_scores(bm25_results)

            # 3. 合并
            merged = _dedup_and_merge(
                dense_norm, bm25_norm,
                dense_weight=dense_weight,
                bm25_weight=bm25_weight,
            )

            # 4. 取 top_n
            final_results = merged[:top_n]

            logger.debug(
                f"Hybrid 检索完成: query='{query[:50]}', "
                f"dense={len(dense_results)}, bm25={len(bm25_results)}, "
                f"merged={len(merged)}, final={len(final_results)}"
            )

            # 打印融合统计
            from_both = sum(1 for r in final_results if len(r.get("retrieval_sources", [])) > 1)
            dense_only = sum(1 for r in final_results if r.get("retrieval_sources") == ["dense"])
            bm25_only = sum(1 for r in final_results if r.get("retrieval_sources") == ["bm25"])
            logger.info(
                f"Hybrid 融合统计: both={from_both}, dense_only={dense_only}, bm25_only={bm25_only}"
            )

            return ToolResult(
                success=True,
                data={
                    "results": final_results,
                    "total": len(final_results),
                    "source": "hybrid",
                    "fusion_stats": {
                        "dense_count": len(dense_results),
                        "bm25_count": len(bm25_results),
                        "merged_count": len(merged),
                        "from_both": from_both,
                        "dense_only": dense_only,
                        "bm25_only": bm25_only,
                    },
                },
                tool_name=self.name,
            )

        except Exception as e:
            logger.error(f"Hybrid 检索失败: {e}")
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )


# 创建全局实例
hybrid_retriever_tool = HybridRetrieverTool()
