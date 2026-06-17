"""
Evidence Verifier Node

证据充分性门控：判断检索结果是否足够支撑回答。
不足时返回 'insufficient' 状态，阻止无证据生成。
"""

from typing import Dict, Any
from .base import WorkflowNode

# 阈值配置
MIN_SCORE_THRESHOLD = 0.3    # 最高分 chunk 低于此值 → insufficient
MIN_EVIDENCE_COUNT = 2       # 至少需要 2 条 evidence
LOW_SCORE_THRESHOLD = 0.15   # 低分证据不算


class EvidenceVerifierNode(WorkflowNode):
    """
    检查检索证据是否充分。

    规则：
    - 无 evidence → insufficient
    - top-1 score < MIN_SCORE_THRESHOLD → insufficient
    - evidence count < MIN_EVIDENCE_COUNT → insufficient
    - 否则 → sufficient
    """

    node_name = "verify_evidence"
    step_type = "verification"

    def _run(self, agent_run_id, workspace_id, input_data, db_session=None) -> Dict[str, Any]:
        evidence_pack = input_data.get("evidence_pack", {})
        items = evidence_pack.get("items", [])

        if not items:
            return {
                "verdict": "insufficient",
                "reason": "No evidence retrieved. The knowledge base does not contain relevant information for this query.",
                "score_stats": {},
                "recommendation": "ask_user_for_more_material",
            }

        scores = [item.get("score", 0) for item in items]
        top_score = scores[0] if scores else 0
        avg_score = sum(scores) / len(scores) if scores else 0
        quality_items = [s for s in scores if s >= LOW_SCORE_THRESHOLD]

        score_stats = {
            "top_score": round(top_score, 4),
            "avg_score": round(avg_score, 4),
            "evidence_count": len(items),
            "quality_count": len(quality_items),
        }

        # Gate 1: 最高分太低
        if top_score < MIN_SCORE_THRESHOLD:
            return {
                "verdict": "insufficient",
                "reason": f"Top evidence score ({top_score:.3f}) below threshold ({MIN_SCORE_THRESHOLD}).",
                "score_stats": score_stats,
                "recommendation": "ask_user_for_more_material",
            }

        # Gate 2: 证据数量太少
        if len(items) < MIN_EVIDENCE_COUNT:
            return {
                "verdict": "insufficient",
                "reason": f"Only {len(items)} evidence items found (need >= {MIN_EVIDENCE_COUNT}).",
                "score_stats": score_stats,
                "recommendation": "ask_user_for_more_material",
            }

        return {
            "verdict": "sufficient",
            "reason": f"Evidence is sufficient: {len(items)} items, top_score={top_score:.3f}.",
            "score_stats": score_stats,
            "recommendation": "proceed_to_generation",
        }
