"""
Report Writing Skill

基于 ReportComposerService 的汇报生成 Skill，支持 material/work_notes/fusion 三种模式。
"""

from typing import Dict, Any, List, Optional
from .base import BaseSkill, SkillResult


class ReportWritingSkill(BaseSkill):
    """汇报生成 Skill。"""

    name = "report_writing"
    description = "根据材料证据和用户工作描述生成汇报，支持写作风格注入和质量 critic"
    input_schema = {
        "title": "string (required)",
        "source_ids": "list[string] (optional)",
        "work_notes": "string (optional)",
        "requirements": "string (optional)",
        "use_writing_style": "bool (default true)",
    }
    required_tools = ["knowledge_retrieval", "report_composer"]
    uses_memory = ["writing_style", "project_memory"]
    eval_cases = ["report_basic", "report_with_style"]

    def execute(self, workspace_id: str, **kwargs) -> SkillResult:
        title = kwargs.get("title", "")
        if not title:
            return SkillResult(False, error="title is required")

        source_ids = kwargs.get("source_ids")
        work_notes = kwargs.get("work_notes", "")
        requirements = kwargs.get("requirements", "")
        use_writing_style = kwargs.get("use_writing_style", True)

        from ..db.session import SessionLocal
        from ..core.vector_store_factory import get_vector_store
        from ..services.report_composer_service import ReportComposerService
        from ..services.writing_style_service import WritingStyleService

        db = SessionLocal()
        try:
            vector_store = get_vector_store()
            composer = ReportComposerService(db, vector_store)

            # 加载写作风格
            writing_style = None
            if use_writing_style:
                style_svc = WritingStyleService(db)
                latest = style_svc.get_latest(workspace_id)
                if latest:
                    writing_style = latest.get("profile")

            result = composer.compose(
                workspace_id=workspace_id,
                title=title,
                source_ids=source_ids,
                work_notes=work_notes,
                requirements=requirements,
                writing_style=writing_style,
            )

            return SkillResult(
                success=result.get("success", False),
                data={
                    "document_id": result.get("document_id"),
                    "title": result.get("title"),
                    "content": result.get("content", ""),
                    "report_type": result.get("report_type"),
                    "citation_map": result.get("citation_map", {}),
                    "critic_result": result.get("critic_result", {}),
                    "structured_notes": result.get("structured_notes", {}),
                },
                error=result.get("error"),
            )
        except Exception as e:
            return SkillResult(False, error=str(e))
        finally:
            db.close()
