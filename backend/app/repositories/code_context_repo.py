"""
CodeContext Repository

代码上下文数据库操作。
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.code_context import CodeContext


class CodeContextRepository:
    """代码上下文仓库"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, context: CodeContext) -> CodeContext:
        """创建代码上下文"""
        self.db.add(context)
        self.db.flush()
        return context

    def get_by_id(self, context_id: str) -> Optional[CodeContext]:
        """根据 ID 获取代码上下文"""
        return self.db.query(CodeContext).filter(CodeContext.id == context_id).first()

    def get_by_workspace(
        self,
        workspace_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> List[CodeContext]:
        """获取工作区的代码上下文"""
        return (
            self.db.query(CodeContext)
            .filter(CodeContext.workspace_id == workspace_id)
            .order_by(CodeContext.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

    def get_latest_by_workspace(self, workspace_id: str) -> Optional[CodeContext]:
        """获取工作区最新的代码上下文"""
        return (
            self.db.query(CodeContext)
            .filter(CodeContext.workspace_id == workspace_id)
            .order_by(CodeContext.created_at.desc())
            .first()
        )

    def count_by_workspace(self, workspace_id: str) -> int:
        """统计工作区的代码上下文数"""
        return self.db.query(CodeContext).filter(
            CodeContext.workspace_id == workspace_id
        ).count()

    def update(self, context_id: str, **kwargs) -> Optional[CodeContext]:
        """更新代码上下文"""
        context = self.get_by_id(context_id)
        if not context:
            return None
        for key, value in kwargs.items():
            if hasattr(context, key):
                setattr(context, key, value)
        self.db.flush()
        return context
