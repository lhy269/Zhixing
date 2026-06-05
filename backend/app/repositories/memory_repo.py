"""
MemoryEvent / UserMemory Repository

记忆数据库操作。
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.memory_event import MemoryEvent
from ..models.user_memory import UserMemory


class MemoryEventRepository:
    """记忆事件仓库"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, event: MemoryEvent) -> MemoryEvent:
        """创建记忆事件"""
        self.db.add(event)
        self.db.flush()
        return event

    def get_by_id(self, event_id: str) -> Optional[MemoryEvent]:
        """根据 ID 获取记忆事件"""
        return self.db.query(MemoryEvent).filter(MemoryEvent.id == event_id).first()

    def get_by_workspace(
        self,
        workspace_id: str,
        event_type: str = None,
        page: int = 1,
        page_size: int = 50,
    ) -> List[MemoryEvent]:
        """获取工作区的记忆事件"""
        query = self.db.query(MemoryEvent).filter(
            MemoryEvent.workspace_id == workspace_id
        )

        if event_type:
            query = query.filter(MemoryEvent.event_type == event_type)

        return (
            query.order_by(MemoryEvent.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

    def count_by_workspace(self, workspace_id: str, event_type: str = None) -> int:
        """统计工作区的记忆事件数"""
        query = self.db.query(MemoryEvent).filter(
            MemoryEvent.workspace_id == workspace_id
        )

        if event_type:
            query = query.filter(MemoryEvent.event_type == event_type)

        return query.count()


class UserMemoryRepository:
    """用户记忆仓库"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, memory: UserMemory) -> UserMemory:
        """创建用户记忆"""
        self.db.add(memory)
        self.db.flush()
        return memory

    def get_by_id(self, memory_id: str) -> Optional[UserMemory]:
        """根据 ID 获取用户记忆"""
        return self.db.query(UserMemory).filter(UserMemory.id == memory_id).first()

    def get_by_workspace(
        self,
        workspace_id: str,
        memory_type: str = None,
        page: int = 1,
        page_size: int = 50,
    ) -> List[UserMemory]:
        """获取工作区的用户记忆"""
        query = self.db.query(UserMemory).filter(
            UserMemory.workspace_id == workspace_id
        )

        if memory_type:
            query = query.filter(UserMemory.memory_type == memory_type)

        return (
            query.order_by(UserMemory.updated_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

    def count_by_workspace(self, workspace_id: str, memory_type: str = None) -> int:
        """统计工作区的用户记忆数"""
        query = self.db.query(UserMemory).filter(
            UserMemory.workspace_id == workspace_id
        )

        if memory_type:
            query = query.filter(UserMemory.memory_type == memory_type)

        return query.count()

    def update(self, memory_id: str, **kwargs) -> Optional[UserMemory]:
        """更新用户记忆"""
        memory = self.get_by_id(memory_id)
        if not memory:
            return None

        for key, value in kwargs.items():
            if hasattr(memory, key):
                setattr(memory, key, value)

        self.db.flush()
        return memory
