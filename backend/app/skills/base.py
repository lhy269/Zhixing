"""
Skill Base

Skill 是任务级工作流抽象，编排多个 Tool/Service。
与 Tool 的区别：Tool 是原子能力，Skill 是任务流程。
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional


class SkillResult:
    """Skill 执行结果。"""

    def __init__(self, success: bool, data: Dict[str, Any] = None, error: str = None):
        self.success = success
        self.data = data or {}
        self.error = error


class BaseSkill(ABC):
    """Skill 基类。"""

    name: str = ""
    description: str = ""
    input_schema: Dict[str, Any] = {}
    output_schema: Dict[str, Any] = {}
    required_tools: List[str] = []
    uses_memory: List[str] = []
    eval_cases: List[str] = []

    @abstractmethod
    def execute(self, workspace_id: str, **kwargs) -> SkillResult:
        """执行 Skill。"""
        ...

    def to_schema(self) -> Dict[str, Any]:
        """导出 Skill schema。"""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
            "output_schema": self.output_schema,
            "required_tools": self.required_tools,
            "uses_memory": self.uses_memory,
            "eval_cases": self.eval_cases,
        }
