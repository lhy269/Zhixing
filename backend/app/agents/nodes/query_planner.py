"""
Query Planner Node

从用户输入提取结构化检索 query。规则型，不调 LLM。
"""

from typing import Dict, Any, List
from .base import WorkflowNode


class QueryPlannerNode(WorkflowNode):
    """将用户问题/请求转换为检索 queries。"""

    node_name = "query_planner"
    step_type = "planning"

    def _run(self, agent_run_id, workspace_id, input_data, db_session=None) -> Dict[str, Any]:
        question = input_data.get("question", "")
        requirements = input_data.get("requirements", "")

        combined = f"{question} {requirements}".strip()
        if not combined:
            return {"queries": [], "plan_summary": "no query provided"}

        # 提取主要查询（原始问题作为主 query）
        queries = [question] if question else [requirements]

        # 如果问题包含 "贡献/局限/未来" 类关键词，生成补充查询
        supplements = []
        combined_lower = combined.lower()

        if any(kw in combined_lower for kw in ["贡献", "contribution", "创新", "novel"]):
            supplements.append("contributions novelty framework")
        if any(kw in combined_lower for kw in ["局限", "limitation", "未来", "future"]):
            supplements.append("limitations future work challenges")
        if any(kw in combined_lower for kw in ["方法", "method", "架构", "architecture", "算法", "algorithm"]):
            supplements.append("proposed method architecture approach")
        if any(kw in combined_lower for kw in ["实验", "experiment", "结果", "result", "效果", "performance"]):
            supplements.append("experimental results accuracy performance")
        if any(kw in combined_lower for kw in ["数据", "data", "处理", "processing", "转换", "transform"]):
            supplements.append("data processing transformation")

        # 去重 + 限制数量
        all_queries = queries + supplements
        unique = list(dict.fromkeys(all_queries))  # 保持顺序去重

        plan_summary = (
            f"Extracted {len(unique)} search queries from user input "
            f"({len(supplements)} supplementary)"
        )

        return {
            "queries": unique[:5],  # 最多 5 个 query
            "plan_summary": plan_summary,
            "original_question": question,
        }
