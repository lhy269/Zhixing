"""
PaperNote Service

论文笔记服务，负责生成、查询、更新、删除笔记。
"""

import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from ..repositories.paper_repo import PaperRepository
from ..repositories.paper_chunk_repo import PaperChunkRepository
from ..repositories.paper_note_repo import PaperNoteRepository
from ..tools.document.paper_note_extractor import paper_note_extractor_tool
from ..tools.document.paper_note_validator import paper_note_validator_tool
from ..core.exceptions import NotFoundException


class PaperNoteService:
    """论文笔记服务"""

    def __init__(self, db: Session):
        self.paper_repo = PaperRepository(db)
        self.chunk_repo = PaperChunkRepository(db)
        self.note_repo = PaperNoteRepository(db)

    def generate_note(
        self,
        paper_id: str,
        workspace_goal: str = None,
        regenerate: bool = False,
    ) -> Dict[str, Any]:
        """
        生成结构化笔记

        Args:
            paper_id: 论文 ID
            workspace_goal: 工作区目标
            regenerate: 是否重新生成

        Returns:
            Dict: 生成结果
        """
        # 1. 检查论文是否存在
        paper = self.paper_repo.get_by_id(paper_id)
        if not paper:
            raise NotFoundException("Paper", paper_id)

        # 2. 检查是否已有笔记
        existing_note = self.note_repo.get_latest_by_paper_id(paper_id)
        if existing_note and not regenerate:
            if existing_note.status == "completed":
                return {
                    "success": True,
                    "paper_id": paper_id,
                    "note": self._note_to_dict(existing_note),
                    "tool_called": [],
                    "message": "Note already exists, returning existing note.",
                }

        # 3. 检查论文是否已 index
        chunks = self.chunk_repo.get_by_paper_id(paper_id)
        if not chunks:
            return {
                "success": False,
                "error_type": "paper_not_indexed",
                "message": "Paper must be indexed before generating structured notes.",
                "tool_called": [],
            }

        # 4. 准备 chunks 数据
        chunks_data = [
            {
                "id": chunk.id,
                "text": chunk.text,
                "chunk_index": chunk.chunk_index,
            }
            for chunk in chunks
        ]

        # 5. 调用 extractor 生成笔记
        extractor_result = paper_note_extractor_tool.run(
            paper_id=paper_id,
            chunks=chunks_data,
            workspace_goal=workspace_goal,
        )

        if not extractor_result.success:
            # 保存失败状态
            note_data = {
                "id": str(uuid.uuid4()),
                "paper_id": paper_id,
                "workspace_id": paper.workspace_id,
                "status": "failed",
                "error_message": extractor_result.error,
            }
            self.note_repo.create(note_data)
            return {
                "success": False,
                "error_type": "extraction_failed",
                "message": extractor_result.error,
                "tool_called": ["paper_note_extractor"],
            }

        note_data = extractor_result.data

        # 6. 校验笔记
        valid_chunk_ids = [c.id for c in chunks]
        validator_result = paper_note_validator_tool.run(
            note_data=note_data,
            paper_id=paper_id,
            valid_chunk_ids=valid_chunk_ids,
        )

        if validator_result.success:
            validation_data = validator_result.data
            if not validation_data.get("is_valid"):
                # 保存失败状态
                note_data = {
                    "id": str(uuid.uuid4()),
                    "paper_id": paper_id,
                    "workspace_id": paper.workspace_id,
                    "status": "failed",
                    "error_message": str(validation_data.get("errors", [])),
                }
                self.note_repo.create(note_data)
                return {
                    "success": False,
                    "error_type": "paper_note_validation_failed",
                    "message": "Generated PaperNote failed validation.",
                    "details": validation_data.get("errors", []),
                    "tool_called": ["paper_note_extractor", "paper_note_validator"],
                }

        # 7. 保存笔记
        now = datetime.utcnow()
        save_data = {
            "id": str(uuid.uuid4()),
            "paper_id": paper_id,
            "workspace_id": paper.workspace_id,
            "problem_json": note_data.get("problem"),
            "method_json": note_data.get("method"),
            "contribution_json": note_data.get("contribution"),
            "experiment_json": note_data.get("experiment"),
            "results_json": note_data.get("results"),
            "limitations_json": note_data.get("limitations"),
            "relevance_json": note_data.get("relevance"),
            "overall_summary": note_data.get("overall_summary"),
            "read_priority": note_data.get("read_priority", "medium"),
            "source_chunk_ids": note_data.get("source_chunk_ids", []),
            "model_name": note_data.get("model_name"),
            "prompt_version": note_data.get("prompt_version"),
            "status": "completed",
            "generated_at": now,
        }

        # 如果是重新生成，删除旧笔记
        if existing_note and regenerate:
            self.note_repo.delete(existing_note.id)

        note = self.note_repo.create(save_data)

        return {
            "success": True,
            "paper_id": paper_id,
            "note": self._note_to_dict(note),
            "tool_called": ["paper_note_extractor", "paper_note_validator"],
        }

    def get_notes(self, paper_id: str) -> List[Dict[str, Any]]:
        """
        获取论文的所有笔记

        Args:
            paper_id: 论文 ID

        Returns:
            List[Dict]: 笔记列表
        """
        notes = self.note_repo.get_by_paper_id(paper_id)
        return [self._note_to_dict(note) for note in notes]

    def update_note(self, note_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        更新笔记

        Args:
            note_id: 笔记 ID
            data: 更新数据

        Returns:
            Dict: 更新结果
        """
        # 只允许更新特定字段
        allowed_fields = [
            "problem_json", "method_json", "contribution_json",
            "experiment_json", "results_json", "limitations_json",
            "relevance_json", "overall_summary", "read_priority",
        ]
        update_data = {k: v for k, v in data.items() if k in allowed_fields}

        note = self.note_repo.update(note_id, update_data)
        if not note:
            raise NotFoundException("PaperNote", note_id)

        return self._note_to_dict(note)

    def delete_note(self, note_id: str) -> bool:
        """
        删除笔记

        Args:
            note_id: 笔记 ID

        Returns:
            bool: 是否删除成功
        """
        return self.note_repo.delete(note_id)

    def _note_to_dict(self, note) -> Dict[str, Any]:
        """
        将笔记对象转换为字典

        Args:
            note: 笔记对象

        Returns:
            Dict: 笔记字典
        """
        return {
            "id": note.id,
            "paper_id": note.paper_id,
            "workspace_id": note.workspace_id,
            "problem": note.problem_json,
            "method": note.method_json,
            "contribution": note.contribution_json,
            "experiment": note.experiment_json,
            "results": note.results_json,
            "limitations": note.limitations_json,
            "relevance": note.relevance_json,
            "overall_summary": note.overall_summary,
            "read_priority": note.read_priority,
            "source_chunk_ids": note.source_chunk_ids,
            "model_name": note.model_name,
            "prompt_version": note.prompt_version,
            "status": note.status,
            "error_message": note.error_message,
            "created_at": note.created_at.isoformat() if note.created_at else None,
            "updated_at": note.updated_at.isoformat() if note.updated_at else None,
            "generated_at": note.generated_at.isoformat() if note.generated_at else None,
        }
