"""
TaskPlan 数据模型

保存任务计划。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime
from ..db.base import Base


class TaskPlan(Base):
    """任务计划"""

    __tablename__ = "task_plans"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 关联
    workspace_id = Column(String(36), nullable=False, index=True)

    # 任务计划信息
    title = Column(String(200), nullable=False, comment="任务计划标题")
    description = Column(Text, comment="任务计划描述")

    # 状态：pending / in_progress / completed
    status = Column(String(20), default="pending", comment="pending/in_progress/completed")

    # 元数据
    model_name = Column(String(100), comment="使用的模型")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment="更新时间")

    def __repr__(self):
        return f"<TaskPlan(id={self.id}, title={self.title}, status={self.status})>"
