"""
TaskItem 数据模型

保存任务项。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, Integer
from ..db.base import Base


class TaskItem(Base):
    """任务项"""

    __tablename__ = "task_items"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 关联
    task_plan_id = Column(String(36), nullable=False, index=True)

    # 任务项信息
    title = Column(String(200), nullable=False, comment="任务标题")
    description = Column(Text, comment="任务描述")
    input_info = Column(Text, comment="输入信息")
    output_info = Column(Text, comment="输出信息")
    risks = Column(Text, comment="风险")
    acceptance_criteria = Column(Text, comment="验收标准")

    # 优先级：high / medium / low
    priority = Column(String(20), default="medium", comment="high/medium/low")

    # 状态：pending / in_progress / completed
    status = Column(String(20), default="pending", comment="pending/in_progress/completed")

    # 排序
    order_index = Column(Integer, default=0, comment="排序索引")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")

    def __repr__(self):
        return f"<TaskItem(id={self.id}, title={self.title}, status={self.status})>"
