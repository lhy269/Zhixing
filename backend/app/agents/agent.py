"""
Agent 调度层

负责调度工具，记录调用过程。
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from ..tools.base import ToolResult
from ..tools.registry import tool_registry


class AgentResult(BaseModel):
    """Agent 执行结果"""
    success: bool
    response: str
    tool_called: List[str] = []
    tool_results: List[Dict[str, Any]] = []
    error: Optional[str] = None


class Agent:
    """Agent 调度层"""

    def __init__(self):
        self.registry = tool_registry

    def run_tool(self, tool_name: str, **kwargs) -> AgentResult:
        """
        运行指定工具

        Args:
            tool_name: 工具名称
            **kwargs: 工具参数

        Returns:
            AgentResult: Agent 执行结果
        """
        # 执行工具
        tool_result = self.registry.execute_tool(tool_name, **kwargs)

        # 构建返回结果
        return AgentResult(
            success=tool_result.success,
            response=self._build_response(tool_name, tool_result),
            tool_called=[tool_name],
            tool_results=[tool_result.model_dump()],
            error=tool_result.error if not tool_result.success else None,
        )

    def _build_response(self, tool_name: str, result: ToolResult) -> str:
        """
        构建响应文本

        Args:
            tool_name: 工具名称
            result: 工具结果

        Returns:
            str: 响应文本
        """
        if result.success:
            return f"Tool '{tool_name}' executed successfully"
        else:
            return f"Tool '{tool_name}' failed: {result.error}"

    def list_tools(self) -> List[Dict]:
        """
        列出所有可用工具

        Returns:
            List[Dict]: 工具列表
        """
        return self.registry.list_tools()


# 创建全局 Agent 实例
agent = Agent()
