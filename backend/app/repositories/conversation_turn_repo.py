"""
ConversationTurn Repository

对话记录数据库操作。
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.conversation_turn import ConversationTurn


class ConversationTurnRepository:
    """对话记录仓库"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, turn: ConversationTurn) -> ConversationTurn:
        """创建对话记录"""
        self.db.add(turn)
        self.db.flush()
        return turn

    def get_by_id(self, turn_id: str) -> Optional[ConversationTurn]:
        """根据 ID 获取对话记录"""
        return self.db.query(ConversationTurn).filter(
            ConversationTurn.id == turn_id
        ).first()

    def get_by_workspace(
        self,
        workspace_id: str,
        page: int = 1,
        page_size: int = 50,
        role: Optional[str] = None,
    ) -> List[ConversationTurn]:
        """获取工作区的对话记录"""
        query = self.db.query(ConversationTurn).filter(
            ConversationTurn.workspace_id == workspace_id
        )

        if role:
            query = query.filter(ConversationTurn.role == role)

        return (
            query.order_by(ConversationTurn.created_at.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

    def get_by_paper(
        self,
        paper_id: str,
        page: int = 1,
        page_size: int = 50,
    ) -> List[ConversationTurn]:
        """获取论文的对话记录"""
        return (
            self.db.query(ConversationTurn)
            .filter(ConversationTurn.paper_id == paper_id)
            .order_by(ConversationTurn.created_at.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

    def get_by_agent_run(self, agent_run_id: str) -> List[ConversationTurn]:
        """获取 AgentRun 的对话记录"""
        return (
            self.db.query(ConversationTurn)
            .filter(ConversationTurn.agent_run_id == agent_run_id)
            .order_by(ConversationTurn.created_at.asc())
            .all()
        )

    def count_by_workspace(
        self,
        workspace_id: str,
        role: Optional[str] = None,
    ) -> int:
        """统计工作区的对话记录数"""
        query = self.db.query(ConversationTurn).filter(
            ConversationTurn.workspace_id == workspace_id
        )

        if role:
            query = query.filter(ConversationTurn.role == role)

        return query.count()
