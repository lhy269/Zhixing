"""
Consistency Checker

实现自我一致性校验，对高风险任务生成多个候选方案并选择最佳方案。
"""

from typing import Dict, Any, List
from pydantic import BaseModel
from .react_agent import ReActAgent, ReActResult


class ConsistencyResult(BaseModel):
    """一致性校验结果"""
    success: bool
    best_result: ReActResult
    candidates: List[ReActResult] = []
    consensus_score: float = 0.0
    reasoning_summary: str = ""


class ConsistencyChecker:
    """自我一致性校验器"""

    # 高风险意图
    HIGH_RISK_INTENTS = [
        "task_planning",
        "code_planning",
        "report_generation",
        "project_alignment",
    ]

    def __init__(self):
        self.react_agent = ReActAgent()
        self.num_candidates = 3

    def check(
        self,
        message: str,
        intent: str,
        context: Dict = None,
        agent_run_id: str = None,
    ) -> ConsistencyResult:
        """
        执行自我一致性校验

        Args:
            message: 用户输入
            intent: 意图
            context: 上下文
            agent_run_id: Agent 运行 ID（用于记录 ToolCall）

        Returns:
            ConsistencyResult: 校验结果
        """
        # 判断是否需要自我一致性
        if intent not in self.HIGH_RISK_INTENTS:
            # 低风险任务，直接执行
            result = self.react_agent.run(message, intent, context, agent_run_id=agent_run_id)
            return ConsistencyResult(
                success=True,
                best_result=result,
                candidates=[result],
                consensus_score=1.0,
                reasoning_summary="低风险任务，无需自我一致性校验。",
            )

        # 高风险任务，生成多个候选方案
        candidates = []
        for i in range(self.num_candidates):
            result = self.react_agent.run(message, intent, context, agent_run_id=agent_run_id)
            candidates.append(result)

        # 选择最佳方案
        best_result = self._select_best(candidates)

        # 计算一致性分数
        consensus_score = self._calculate_consensus(candidates)

        # 生成推理摘要
        reasoning_summary = self._generate_reasoning_summary(candidates, best_result)

        return ConsistencyResult(
            success=True,
            best_result=best_result,
            candidates=candidates,
            consensus_score=consensus_score,
            reasoning_summary=reasoning_summary,
        )

    def _select_best(self, candidates: List[ReActResult]) -> ReActResult:
        """
        选择最佳方案

        Args:
            candidates: 候选方案列表

        Returns:
            ReActResult: 最佳方案
        """
        # 简单策略：选择第一个成功的方案
        for candidate in candidates:
            if candidate.success:
                return candidate

        # 如果都失败，返回第一个
        return candidates[0]

    def _calculate_consensus(self, candidates: List[ReActResult]) -> float:
        """
        计算一致性分数

        Args:
            candidates: 候选方案列表

        Returns:
            float: 一致性分数 (0-1)
        """
        if not candidates:
            return 0.0

        # 统计成功的方案数
        success_count = sum(1 for c in candidates if c.success)
        return success_count / len(candidates)

    def _generate_reasoning_summary(self, candidates: List[ReActResult], best: ReActResult) -> str:
        """
        生成推理摘要

        Args:
            candidates: 候选方案列表
            best: 最佳方案

        Returns:
            str: 推理摘要
        """
        summary = f"自我一致性校验：\n"
        summary += f"- 生成 {len(candidates)} 个候选方案\n"
        summary += f"- 成功方案数：{sum(1 for c in candidates if c.success)}\n"
        summary += f"- 一致性分数：{self._calculate_consensus(candidates):.2f}\n"
        summary += f"- 选择方案：{best.reasoning_summary}\n"

        return summary


# 创建全局实例
consistency_checker = ConsistencyChecker()
