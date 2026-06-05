"""
WorkflowSession Repository

工作流会话数据库操作。
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session
from ..models.workflow_session import WorkflowSession


class WorkflowSessionRepository:
    """工作流会话仓库"""

    def __init__(self, db: Session):
        self.db = db

    def get_or_create(self, workspace_id: str) -> WorkflowSession:
        """
        获取或创建会话

        Args:
            workspace_id: 工作区 ID

        Returns:
            WorkflowSession: 会话对象
        """
        session = self.get_by_workspace(workspace_id)
        if not session:
            session = self.create(workspace_id)
        return session

    def create(self, workspace_id: str) -> WorkflowSession:
        """创建会话"""
        import uuid
        session = WorkflowSession(
            id=str(uuid.uuid4()),
            workspace_id=workspace_id,
            current_stage="chat",
            active_paper_ids=[],
            temporary_context={},
        )
        self.db.add(session)
        self.db.flush()
        return session

    def get_by_id(self, session_id: str) -> Optional[WorkflowSession]:
        """根据 ID 获取会话"""
        return self.db.query(WorkflowSession).filter(
            WorkflowSession.id == session_id
        ).first()

    def get_by_workspace(self, workspace_id: str) -> Optional[WorkflowSession]:
        """获取工作区的会话"""
        return self.db.query(WorkflowSession).filter(
            WorkflowSession.workspace_id == workspace_id
        ).first()

    def update(self, session_id: str, **kwargs) -> Optional[WorkflowSession]:
        """更新会话"""
        session = self.get_by_id(session_id)
        if not session:
            return None

        for key, value in kwargs.items():
            if hasattr(session, key):
                setattr(session, key, value)

        session.updated_at = datetime.utcnow()
        self.db.flush()
        return session

    def update_stage(self, session_id: str, stage: str) -> Optional[WorkflowSession]:
        """更新当前阶段"""
        return self.update(session_id, current_stage=stage)

    def update_intent(self, session_id: str, intent: str) -> Optional[WorkflowSession]:
        """更新最近意图"""
        return self.update(session_id, last_user_intent=intent)

    def add_paper(self, session_id: str, paper_id: str) -> Optional[WorkflowSession]:
        """添加选中的论文"""
        session = self.get_by_id(session_id)
        if not session:
            return None

        active_papers = session.active_paper_ids or []
        if paper_id not in active_papers:
            active_papers.append(paper_id)
            session.active_paper_ids = active_papers
            session.updated_at = datetime.utcnow()
            self.db.flush()

        return session

    def remove_paper(self, session_id: str, paper_id: str) -> Optional[WorkflowSession]:
        """移除选中的论文"""
        session = self.get_by_id(session_id)
        if not session:
            return None

        active_papers = session.active_paper_ids or []
        if paper_id in active_papers:
            active_papers.remove(paper_id)
            session.active_paper_ids = active_papers
            session.updated_at = datetime.utcnow()
            self.db.flush()

        return session
