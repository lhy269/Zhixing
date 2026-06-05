"""
WorkflowSession 数据模型

保存短期工作流状态。
"""

from datetime import datetime
from sqlalchemy import Column, String, DateTime, JSON
from ..db.base import Base


class WorkflowSession(Base):
    """工作流会话"""

    __tablename__ = "workflow_sessions"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 关联
    workspace_id = Column(String(36), nullable=False, index=True)

    # 状态
    current_stage = Column(String(50), default="chat", comment="当前阶段：chat/search/index/qa/planning")
    active_paper_ids = Column(JSON, default=list, comment="选中的论文 ID 列表")
    active_task_plan_id = Column(String(36), nullable=True, comment="当前任务计划 ID")
    active_code_context_id = Column(String(36), nullable=True, comment="当前代码上下文 ID")
    last_user_intent = Column(String(50), nullable=True, comment="最近用户意图")
    temporary_context = Column(JSON, default=dict, comment="临时上下文")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment="更新时间")

    def __repr__(self):
        return f"<WorkflowSession(id={self.id}, workspace_id={self.workspace_id}, stage={self.current_stage})>"
