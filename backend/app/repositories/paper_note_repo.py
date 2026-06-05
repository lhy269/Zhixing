"""
PaperNote Repository

封装 PaperNote 的数据库读写操作。
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import desc
from ..models.paper_note import PaperNote


class PaperNoteRepository:
    """论文笔记仓库"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, note_data: dict) -> PaperNote:
        """
        创建论文笔记

        Args:
            note_data: 笔记数据

        Returns:
            PaperNote: 创建的笔记
        """
        note = PaperNote(**note_data)
        self.db.add(note)
        self.db.commit()
        self.db.refresh(note)
        return note

    def get_by_id(self, note_id: str) -> Optional[PaperNote]:
        """
        根据 ID 获取笔记

        Args:
            note_id: 笔记 ID

        Returns:
            Optional[PaperNote]: 笔记或 None
        """
        return self.db.query(PaperNote).filter(PaperNote.id == note_id).first()

    def get_by_paper_id(self, paper_id: str) -> List[PaperNote]:
        """
        获取论文的所有笔记

        Args:
            paper_id: 论文 ID

        Returns:
            List[PaperNote]: 笔记列表
        """
        return (
            self.db.query(PaperNote)
            .filter(PaperNote.paper_id == paper_id)
            .order_by(desc(PaperNote.created_at))
            .all()
        )

    def get_by_workspace(self, workspace_id: str) -> List[PaperNote]:
        """
        获取工作区的所有笔记

        Args:
            workspace_id: 工作区 ID

        Returns:
            List[PaperNote]: 笔记列表
        """
        return (
            self.db.query(PaperNote)
            .filter(PaperNote.workspace_id == workspace_id)
            .order_by(desc(PaperNote.created_at))
            .all()
        )

    def get_latest_by_paper_id(self, paper_id: str) -> Optional[PaperNote]:
        """
        获取论文的最新笔记

        Args:
            paper_id: 论文 ID

        Returns:
            Optional[PaperNote]: 最新笔记或 None
        """
        return (
            self.db.query(PaperNote)
            .filter(PaperNote.paper_id == paper_id)
            .order_by(desc(PaperNote.created_at))
            .first()
        )

    def update(self, note_id: str, data: dict) -> Optional[PaperNote]:
        """
        更新笔记

        Args:
            note_id: 笔记 ID
            data: 更新数据

        Returns:
            Optional[PaperNote]: 更新后的笔记或 None
        """
        note = self.get_by_id(note_id)
        if not note:
            return None

        for key, value in data.items():
            if hasattr(note, key):
                setattr(note, key, value)

        self.db.commit()
        self.db.refresh(note)
        return note

    def delete(self, note_id: str) -> bool:
        """
        删除笔记

        Args:
            note_id: 笔记 ID

        Returns:
            bool: 是否删除成功
        """
        note = self.get_by_id(note_id)
        if not note:
            return False

        self.db.delete(note)
        self.db.commit()
        return True

    def upsert_by_paper_id(self, paper_id: str, data: dict) -> PaperNote:
        """
        更新或插入笔记

        Args:
            paper_id: 论文 ID
            data: 笔记数据

        Returns:
            PaperNote: 笔记
        """
        existing = self.get_latest_by_paper_id(paper_id)
        if existing:
            return self.update(existing.id, data)
        else:
            return self.create(data)
