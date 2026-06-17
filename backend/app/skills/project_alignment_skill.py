"""
Project Alignment Skill

分析项目状态与材料的关系，识别可借鉴点、风险、扩展方向。
"""

from typing import Dict, Any
from .base import BaseSkill, SkillResult


class ProjectAlignmentSkill(BaseSkill):
    """项目状态对齐 Skill。"""

    name = "project_alignment"
    description = "分析项目状态，识别可借鉴点、不适合的方向、扩展方向和优先级"
    input_schema = {
        "workspace_id": "string (required)",
    }
    required_tools = ["project_alignment_service"]
    uses_memory = ["project_context"]
    eval_cases = ["alignment_basic"]

    def execute(self, workspace_id: str, **kwargs) -> SkillResult:
        from ..db.session import SessionLocal
        from ..services.project_alignment_service import ProjectAlignmentService

        db = SessionLocal()
        try:
            svc = ProjectAlignmentService(db)
            result = svc.align(workspace_id)
            return SkillResult(
                success=result.get("success", False),
                data=result,
                error=result.get("error"),
            )
        except Exception as e:
            return SkillResult(False, error=str(e))
        finally:
            db.close()
