"""
ReportDocument Service

汇报文档生成服务。
"""

import uuid
import json
import os
import logging
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from ..repositories.workspace_repo import WorkspaceRepository
from ..repositories.paper_note_repo import PaperNoteRepository
from ..repositories.task_plan_repo import TaskPlanRepository, TaskItemRepository
from ..repositories.code_plan_repo import CodePlanRepository
from ..repositories.report_template_repo import ReportTemplateRepository
from ..repositories.report_document_repo import ReportDocumentRepository
from ..repositories.memory_repo import UserMemoryRepository
from ..models.report_document import ReportDocument
from ..core.config import settings
from ..prompts.report_document_prompt import (
    build_report_document_prompt,
    format_workspace_summary,
)

logger = logging.getLogger(__name__)


def _get_llm_client():
    """延迟导入 llm_client，避免模块级别初始化。"""
    from ..core.llm import llm_client
    return llm_client


class ReportDocumentService:
    """汇报文档生成服务"""

    def __init__(self, db: Session):
        self.db = db
        self.workspace_repo = WorkspaceRepository(db)
        self.paper_note_repo = PaperNoteRepository(db)
        self.task_plan_repo = TaskPlanRepository(db)
        self.task_item_repo = TaskItemRepository(db)
        self.code_plan_repo = CodePlanRepository(db)
        self.template_repo = ReportTemplateRepository(db)
        self.document_repo = ReportDocumentRepository(db)
        self.memory_repo = UserMemoryRepository(db)

    def generate(
        self,
        workspace_id: str,
        template_id: str = None,
        title: str = "项目汇报",
        requirements: str = "",
        work_summary: str = "",
        use_writing_style: bool = True,
    ) -> Dict[str, Any]:
        """
        生成汇报文档

        Args:
            workspace_id: 工作区 ID
            template_id: 模板 ID（可选）
            title: 文档标题
            requirements: 额外需求
            work_summary: 用户补充的本阶段工作说明
            use_writing_style: 是否注入写作风格画像

        Returns:
            Dict: 生成结果
        """
        # 1. 获取 Workspace
        workspace = self.workspace_repo.get_by_id(workspace_id)
        if not workspace:
            return {"success": False, "error": "工作区不存在"}

        # 2. 获取论文笔记
        paper_notes = self.paper_note_repo.get_by_workspace(workspace_id)
        paper_notes_summary = self._format_paper_notes(paper_notes)

        # 3. 获取任务计划
        task_plan = self.task_plan_repo.get_latest_by_workspace(workspace_id)
        task_plan_summary = "暂无任务计划"
        if task_plan:
            task_items = self.task_item_repo.get_by_plan(task_plan.id)
            task_plan_summary = self._format_task_plan(task_plan, task_items)

        # 4. 获取代码规划
        code_plan = self.code_plan_repo.get_latest_by_workspace(workspace_id)
        code_plan_summary = "暂无代码规划"
        if code_plan:
            code_plan_summary = self._format_code_plan(code_plan)

        # 5. 获取模板标题结构
        template_headings = None
        if template_id:
            template = self.template_repo.get_by_id(template_id)
            if template:
                template_headings = template.headings

        # 6. 获取最新写作风格画像
        writing_style = ""
        if use_writing_style:
            memories = self.memory_repo.get_by_workspace(
                workspace_id=workspace_id,
                memory_type="writing_style",
                page=1,
                page_size=1,
            )
            if memories:
                writing_style = memories[0].content

        # 7. 构建 prompt 并调用 LLM
        prompt = build_report_document_prompt(
            workspace_summary=format_workspace_summary(workspace),
            paper_notes_summary=paper_notes_summary,
            task_plan_summary=task_plan_summary,
            code_plan_summary=code_plan_summary,
            template_headings=template_headings,
            title=title,
            requirements=requirements,
            work_summary=work_summary,
            writing_style=writing_style,
        )

        try:
            response = _get_llm_client().chat(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=4000,
                temperature=0.3,
            )

            # 8. 解析 JSON 响应
            document_data = self._parse_response(response)

            # 9. 保存 ReportDocument
            document = ReportDocument(
                id=str(uuid.uuid4()),
                workspace_id=workspace_id,
                template_id=template_id,
                title=document_data.get("title", title),
                content=document_data.get("sections", []),
                model_name=settings.get_llm_config()["model"],
                paper_count=len(paper_notes),
            )
            self.document_repo.create(document)
            self.db.commit()

            return {
                "success": True,
                "id": document.id,
                "document_id": document.id,
                "workspace_id": workspace_id,
                "title": document.title,
                "content": document.content,
                "paper_count": len(paper_notes),
                "created_at": document.created_at.isoformat(),
            }

        except Exception as e:
            logger.error(f"汇报文档生成失败: {e}")
            return {
                "success": False,
                "error": f"汇报文档生成失败: {str(e)}",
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
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                json_str = response[json_start:json_end]
                return json.loads(json_str)
        except json.JSONDecodeError:
            pass

        return {
            "title": "汇报文档",
            "sections": [{"heading": "内容", "content": response}],
        }

    def _format_paper_notes(self, paper_notes: list) -> str:
        """格式化论文笔记"""
        if not paper_notes:
            return "暂无论文笔记"

        parts = []
        for i, note in enumerate(paper_notes[:5], 1):
            part = f"### 论文 {i}"
            if note.overall_summary:
                part += f"\n{note.overall_summary}"
            parts.append(part)

        return "\n\n".join(parts)

    def _format_task_plan(self, task_plan, task_items: list) -> str:
        """格式化任务计划"""
        parts = [f"**{task_plan.title}**"]
        if task_plan.description:
            parts.append(f"\n{task_plan.description}")

        if task_items:
            parts.append("\n### 任务列表")
            for item in task_items:
                parts.append(f"\n- **{item.title}**: {item.description or ''}")

        return "\n".join(parts)

    def _format_code_plan(self, code_plan) -> str:
        """格式化代码规划"""
        parts = [f"**{code_plan.title}**"]
        if code_plan.description:
            parts.append(f"\n{code_plan.description}")

        if code_plan.file_suggestions:
            parts.append("\n### 文件修改建议")
            for suggestion in code_plan.file_suggestions[:5]:
                parts.append(f"\n- {suggestion.get('file_path', '')}: {suggestion.get('description', '')}")

        return "\n".join(parts)

    def get_documents(
        self,
        workspace_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        """
        获取工作区的汇报文档列表

        Args:
            workspace_id: 工作区 ID
            page: 页码
            page_size: 每页数量

        Returns:
            Dict: 文档列表
        """
        documents = self.document_repo.get_by_workspace(
            workspace_id=workspace_id,
            page=page,
            page_size=page_size,
        )

        total = self.document_repo.count_by_workspace(workspace_id)

        return {
            "documents": [
                {
                    "id": d.id,
                    "workspace_id": d.workspace_id,
                    "template_id": d.template_id,
                    "title": d.title,
                    "content": d.content,
                    "file_path": d.file_path,
                    "model_name": d.model_name,
                    "paper_count": d.paper_count,
                    "created_at": d.created_at.isoformat(),
                }
                for d in documents
            ],
            "total": total,
        }

    def get_document_by_id(self, document_id: str) -> Dict[str, Any]:
        """
        获取汇报文档详情

        Args:
            document_id: 文档 ID

        Returns:
            Dict: 文档详情
        """
        document = self.document_repo.get_by_id(document_id)
        if not document:
            return {"success": False, "error": "文档不存在"}

        return {
            "success": True,
            "id": document.id,
            "workspace_id": document.workspace_id,
            "template_id": document.template_id,
            "title": document.title,
            "content": document.content,
            "file_path": document.file_path,
            "model_name": document.model_name,
            "paper_count": document.paper_count,
            "created_at": document.created_at.isoformat(),
        }
