"""
ProjectAlignment Service

项目状态对齐服务。
"""

import uuid
import json
import logging
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from ..repositories.workspace_repo import WorkspaceRepository
from ..repositories.paper_note_repo import PaperNoteRepository
from ..repositories.project_alignment_repo import ProjectAlignmentRepository
from ..models.project_alignment import ProjectAlignment
from ..core.llm import llm_client
from ..core.config import settings
from ..prompts.project_alignment_prompt import build_project_alignment_prompt, format_paper_notes_summary

logger = logging.getLogger(__name__)


class ProjectAlignmentService:
    """项目状态对齐服务"""

    def __init__(self, db: Session):
        self.db = db
        self.workspace_repo = WorkspaceRepository(db)
        self.paper_note_repo = PaperNoteRepository(db)
        self.alignment_repo = ProjectAlignmentRepository(db)

    def align(
        self,
        workspace_id: str,
    ) -> Dict[str, Any]:
        """
        执行项目状态对齐

        Args:
            workspace_id: 工作区 ID

        Returns:
            Dict: 对齐结果
        """
        # 1. 获取 Workspace 状态
        workspace = self.workspace_repo.get_by_id(workspace_id)
        if not workspace:
            return {
                "success": False,
                "error": "工作区不存在",
            }

        # 2. 获取所有 PaperNote
        paper_notes = self.paper_note_repo.get_by_workspace(workspace_id)
        if not paper_notes:
            return {
                "success": False,
                "error": "暂无论文笔记，请先生成论文笔记",
            }

        # 3. 格式化论文笔记
        paper_notes_data = []
        for note in paper_notes:
            paper_notes_data.append({
                "title": note.paper.title if note.paper else "未知标题",
                "problem": note.problem_json.get("summary", "") if note.problem_json else "",
                "method": note.method_json.get("summary", "") if note.method_json else "",
                "contribution": note.contribution_json.get("summary", "") if note.contribution_json else "",
                "results": note.results_json.get("summary", "") if note.results_json else "",
                "limitations": note.limitations_json.get("summary", "") if note.limitations_json else "",
            })

        paper_notes_summary = format_paper_notes_summary(paper_notes_data)

        # 4. 构建 prompt 并调用 LLM
        prompt = build_project_alignment_prompt(
            workspace_goal=workspace.goal or "暂未设置",
            current_progress=str(workspace.current_progress) if workspace.current_progress else "暂未记录",
            constraints=str(workspace.constraints) if workspace.constraints else "暂未设置",
            next_plan=str(workspace.next_plan) if workspace.next_plan else "暂未设置",
            paper_notes_summary=paper_notes_summary,
        )

        try:
            response = llm_client.chat(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2000,
                temperature=0.3,
            )

            # 5. 解析 JSON 响应
            alignment_data = self._parse_response(response)

            # 6. 保存对齐结果
            alignment = ProjectAlignment(
                id=str(uuid.uuid4()),
                workspace_id=workspace_id,
                reference_points=alignment_data.get("reference_points", []),
                non_applicable=alignment_data.get("non_applicable", []),
                extension_directions=alignment_data.get("extension_directions", []),
                risks=alignment_data.get("risks", []),
                priorities=alignment_data.get("priorities", []),
                overall_summary=alignment_data.get("overall_summary", ""),
                model_name=settings.get_llm_config()["model"],
                paper_count=len(paper_notes),
            )
            self.alignment_repo.create(alignment)
            self.db.commit()

            return {
                "success": True,
                "alignment_id": alignment.id,
                "workspace_id": workspace_id,
                "reference_points": alignment.reference_points,
                "non_applicable": alignment.non_applicable,
                "extension_directions": alignment.extension_directions,
                "risks": alignment.risks,
                "priorities": alignment.priorities,
                "overall_summary": alignment.overall_summary,
                "paper_count": len(paper_notes),
            }

        except Exception as e:
            logger.error(f"项目状态对齐失败: {e}")
            return {
                "success": False,
                "error": f"项目状态对齐失败: {str(e)}",
            }

    def _parse_response(self, response: str) -> Dict[str, Any]:
        """
        解析 LLM 响应

        Args:
            response: LLM 响应文本

        Returns:
            Dict: 解析后的数据
        """
        try:
            # 尝试提取 JSON
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                json_str = response[json_start:json_end]
                return json.loads(json_str)
        except json.JSONDecodeError:
            pass

        # 如果解析失败，返回默认结构
        return {
            "reference_points": [],
            "non_applicable": [],
            "extension_directions": [],
            "risks": [],
            "priorities": [],
            "overall_summary": response,
        }

    def get_alignments(
        self,
        workspace_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        """
        获取工作区的对齐记录

        Args:
            workspace_id: 工作区 ID
            page: 页码
            page_size: 每页数量

        Returns:
            Dict: 对齐记录列表
        """
        alignments = self.alignment_repo.get_by_workspace(
            workspace_id=workspace_id,
            page=page,
            page_size=page_size,
        )

        total = self.alignment_repo.count_by_workspace(workspace_id)

        return {
            "alignments": [
                {
                    "id": a.id,
                    "workspace_id": a.workspace_id,
                    "reference_points": a.reference_points,
                    "non_applicable": a.non_applicable,
                    "extension_directions": a.extension_directions,
                    "risks": a.risks,
                    "priorities": a.priorities,
                    "overall_summary": a.overall_summary,
                    "model_name": a.model_name,
                    "paper_count": a.paper_count,
                    "created_at": a.created_at.isoformat(),
                }
                for a in alignments
            ],
            "total": total,
        }

    def get_alignment_by_id(self, alignment_id: str) -> Dict[str, Any]:
        """
        获取对齐记录详情

        Args:
            alignment_id: 对齐记录 ID

        Returns:
            Dict: 对齐记录详情
        """
        alignment = self.alignment_repo.get_by_id(alignment_id)
        if not alignment:
            return {"success": False, "error": "对齐记录不存在"}

        return {
            "success": True,
            "id": alignment.id,
            "workspace_id": alignment.workspace_id,
            "reference_points": alignment.reference_points,
            "non_applicable": alignment.non_applicable,
            "extension_directions": alignment.extension_directions,
            "risks": alignment.risks,
            "priorities": alignment.priorities,
            "overall_summary": alignment.overall_summary,
            "model_name": alignment.model_name,
            "paper_count": alignment.paper_count,
            "created_at": alignment.created_at.isoformat(),
        }
