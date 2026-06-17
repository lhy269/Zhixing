"""
UserMemory 数据模型

保存用户画像、写作风格和工作流偏好。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON, Float
from ..db.base import Base


class UserMemory(Base):
    """用户记忆"""

    __tablename__ = "user_memories"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 关联
    workspace_id = Column(String(36), nullable=False, index=True)

    # 记忆信息
    memory_type = Column(String(50), nullable=False, comment="记忆类型：preference/style/habit/expertise")
    content = Column(Text, nullable=False, comment="记忆内容")

    # 来源
    evidence_source = Column(String(100), nullable=True, comment="证据来源")
    evidence_id = Column(String(36), nullable=True, comment="证据 ID")

    # 元数据
    confidence = Column(Float, default=0.5, comment="置信度：0-1")
    status = Column(String(20), default="active", comment="状态：active/archived/rejected")
    last_used_at = Column(DateTime, nullable=True, comment="最后使用时间")
    user_confirmed = Column(Float, default=0.0, comment="用户确认度：0=未确认, 1=已确认")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment="更新时间")

    def __repr__(self):
        return f"<UserMemory(id={self.id}, type={self.memory_type})>"
