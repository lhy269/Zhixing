"""
MemoryEvent 数据模型

保存项目关键事件。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON, Float
from ..db.base import Base


class MemoryEvent(Base):
    """记忆事件"""

    __tablename__ = "memory_events"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 关联
    workspace_id = Column(String(36), nullable=False, index=True)

    # 事件信息
    source_type = Column(String(50), nullable=False, comment="来源类型：conversation/task/report/alignment")
    source_id = Column(String(36), nullable=True, comment="来源 ID")
    event_type = Column(String(50), nullable=False, comment="事件类型：decision/insight/issue/milestone")
    title = Column(String(200), nullable=False, comment="事件标题")
    content = Column(Text, nullable=False, comment="事件内容")

    # 元数据
    importance = Column(Float, default=0.5, comment="重要性：0-1")
    confidence = Column(Float, default=0.5, comment="置信度：0-1")
    tags = Column(JSON, default=list, comment="标签")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")

    def __repr__(self):
        return f"<MemoryEvent(id={self.id}, type={self.event_type}, title={self.title})>"
