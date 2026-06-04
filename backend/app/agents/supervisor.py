"""
Supervisor

调度层，负责接收用户请求、识别意图、选择工具、执行推理和返回结果。
"""

from typing import Dict, Any, List, Optional
from pydantic import BaseModel
from .intent_router import intent_router
from .react_agent import react_agent, ReActResult
from .consistency_checker import consistency_checker, ConsistencyResult


class SupervisorResult(BaseModel):
    """Supervisor 执行结果"""
    success: bool
    response: str
    intent: str
    tool_called: List[str] = []
    tool_results: List[Dict] = []
    reasoning_summary: str = ""
    consistency_score: float = 1.0


class Supervisor:
    """Supervisor 调度层"""

    def __init__(self):
        self.intent_router = intent_router
        self.react_agent = react_agent
        self.consistency_checker = consistency_checker

    def run(self, message: str, workspace_id: str = "default", context: Dict = None) -> SupervisorResult:
        """
        执行调度

        Args:
            message: 用户输入
            workspace_id: 工作区 ID
            context: 上下文信息

        Returns:
            SupervisorResult: 执行结果
        """
        # 1. 意图识别
        intent_result = self.intent_router.identify_with_confidence(message)
        intent = intent_result["intent"]

        # 2. 执行推理（带自我一致性）
        consistency_result = self.consistency_checker.check(message, intent, context)

        # 3. 构建返回结果
        return SupervisorResult(
            success=consistency_result.success,
            response=consistency_result.best_result.response,
            intent=intent,
            tool_called=consistency_result.best_result.tool_called,
            tool_results=consistency_result.best_result.tool_results,
            reasoning_summary=consistency_result.reasoning_summary,
            consistency_score=consistency_result.consensus_score,
        )

    def run_with_details(self, message: str, workspace_id: str = "default", context: Dict = None) -> Dict[str, Any]:
        """
        执行调度（返回详细信息）

        Args:
            message: 用户输入
            workspace_id: 工作区 ID
            context: 上下文信息

        Returns:
            Dict: 详细执行结果
        """
        # 1. 意图识别
        intent_result = self.intent_router.identify_with_confidence(message)

        # 2. 执行推理（带自我一致性）
        consistency_result = self.consistency_checker.check(message, intent_result["intent"], context)

        # 3. 构建返回结果
        return {
            "success": consistency_result.success,
            "response": consistency_result.best_result.response,
            "intent": intent_result["intent"],
            "intent_confidence": intent_result["confidence"],
            "intent_keyword": intent_result.get("matched_keyword"),
            "tool_called": consistency_result.best_result.tool_called,
            "tool_results": consistency_result.best_result.tool_results,
            "reasoning_summary": consistency_result.reasoning_summary,
            "consistency_score": consistency_result.consensus_score,
            "candidates_count": len(consistency_result.candidates),
        }


# 创建全局实例
supervisor = Supervisor()
