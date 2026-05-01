"""
Tool 基类

定义工具的统一接口和结果结构。
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from pydantic import BaseModel
import time


class ToolResult(BaseModel):
    """工具执行结果"""
    success: bool
    data: Dict[str, Any] = {}
    error: Optional[str] = None
    tool_name: str
    execution_time: float = 0.0


class BaseTool(ABC):
    """工具基类"""

    name: str = ""
    description: str = ""
    parameters: Dict[str, Any] = {}

    @abstractmethod
    def execute(self, **kwargs) -> ToolResult:
        """
        执行工具

        Returns:
            ToolResult: 工具执行结果
        """
        pass

    def run(self, **kwargs) -> ToolResult:
        """
        运行工具（带计时）

        Returns:
            ToolResult: 工具执行结果
        """
        start_time = time.time()
        try:
            result = self.execute(**kwargs)
            result.execution_time = time.time() - start_time
            return result
        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
                execution_time=time.time() - start_time,
            )

    def to_schema(self) -> Dict[str, Any]:
        """
        导出工具 schema（用于 LLM function calling）

        Returns:
            Dict: 工具 schema
        """
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }
