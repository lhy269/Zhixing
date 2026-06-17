"""
Skill Registry

注册和管理所有 Skill。
"""

import logging
from typing import Dict, List, Optional
from .base import BaseSkill, SkillResult

logger = logging.getLogger(__name__)


class SkillRegistry:
    """Skill 注册中心。"""

    def __init__(self):
        self._skills: Dict[str, BaseSkill] = {}

    def register(self, skill: BaseSkill):
        """注册 Skill。"""
        self._skills[skill.name] = skill
        logger.info(f"Registered skill: {skill.name}")

    def get(self, name: str) -> Optional[BaseSkill]:
        """获取 Skill。"""
        return self._skills.get(name)

    def list_skills(self) -> List[Dict]:
        """列出所有 Skill schema。"""
        return [s.to_schema() for s in self._skills.values()]

    def execute(
        self, name: str, workspace_id: str, **kwargs
    ) -> SkillResult:
        """执行 Skill。"""
        skill = self.get(name)
        if not skill:
            return SkillResult(False, error=f"Skill not found: {name}")

        logger.info(f"Executing skill: {name}, workspace={workspace_id}")
        return skill.execute(workspace_id=workspace_id, **kwargs)


# 注册内置 Skills
from .paper_qa_skill import PaperQASkill
from .report_writing_skill import ReportWritingSkill
from .project_alignment_skill import ProjectAlignmentSkill

# 全局实例
skill_registry = SkillRegistry()
skill_registry.register(PaperQASkill())
skill_registry.register(ReportWritingSkill())
skill_registry.register(ProjectAlignmentSkill())
