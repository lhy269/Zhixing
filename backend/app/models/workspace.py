"""
Workspace 数据模型

表示一个持续推进的知识研发工作区。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON
from ..db.base import Base


class Workspace(Base):
    """工作区模型"""

    __tablename__ = "workspaces"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 基本信息
    name = Column(String(100), nullable=False, comment="工作区名称")
    description = Column(Text, nullable=True, comment="工作区描述")

    # 项目状态
    goal = Column(Text, nullable=True, comment="当前项目目标")
    current_progress = Column(JSON, default=list, comment="已完成事项列表")
    constraints = Column(JSON, default=list, comment="限制条件列表")
    next_plan = Column(JSON, default=list, comment="下一步计划列表")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment="更新时间")

    def __repr__(self):
        return f"<Workspace(id={self.id}, name={self.name})>"
