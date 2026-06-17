"""
Citation Checker Node

验证生成回答中的 citation ID 是否有效，是否来自本次检索。
"""

import re
from typing import Dict, Any, List, Set
from .base import WorkflowNode


class CitationCheckerNode(WorkflowNode):
    """
    检查回答中的 citation 有效性。

    验证：
    1. citation ID 格式 [E1] [E2] 是否在 evidence_pack 中存在
    2. 是否存在无效引用（不在 evidence_pack 中的 ID）
    3. 事实性声明是否有至少 1 个 citation
    """

    node_name = "check_citations"
    step_type = "post_processing"

    def _run(self, agent_run_id, workspace_id, input_data, db_session=None) -> Dict[str, Any]:
        answer = input_data.get("answer", "")
        evidence_pack = input_data.get("evidence_pack", {})

        # 提取 citation IDs
        found_ids: Set[str] = set(re.findall(r'\[(E\d+)\]', answer))
        evidence_ids: Set[str] = {
            item.get("evidence_id", "") for item in evidence_pack.get("items", [])
        }

        valid = found_ids & evidence_ids
        invalid = found_ids - evidence_ids
        unused = evidence_ids - found_ids

        # 检查是否有事实性声明但无 citation
        has_factual_claims = len(answer) > 80  # 简短回答可能不需要 citation

        issues = []
        if has_factual_claims and not found_ids:
            issues.append("No citations found in answer with factual claims")
        if invalid:
            issues.append(f"Invalid citation IDs: {', '.join(sorted(invalid))}")

        all_valid = len(invalid) == 0 and (not has_factual_claims or len(valid) > 0 or len(evidence_ids) == 0)

        return {
            "all_citations_valid": all_valid,
            "citation_stats": {
                "total_in_answer": len(found_ids),
                "valid": len(valid),
                "invalid": len(invalid),
                "unused_from_evidence": len(unused),
            },
            "valid_ids": sorted(valid),
            "invalid_ids": sorted(invalid),
            "issues": issues,
        }
