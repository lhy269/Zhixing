"""
AgentRun 数据模型

保存 Agent 运行轨迹。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, Float, JSON
from ..db.base import Base


class AgentRun(Base):
    """Agent 运行记录"""

    __tablename__ = "agent_runs"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 关联
    workspace_id = Column(String(36), nullable=False, index=True)

    # 运行信息
    stage = Column(String(50), nullable=False, comment="当前阶段：chat/search/index/qa/planning")
    intent = Column(String(50), comment="识别的意图")
    input_message = Column(Text, comment="用户输入")
    output_response = Column(Text, comment="Agent 输出")

    # 状态：pending / running / completed / failed
    status = Column(String(20), default="pending", comment="pending/running/completed/failed")
    error_message = Column(Text, comment="错误信息")

    # 推理信息
    reasoning_summary = Column(Text, comment="推理摘要")
    consistency_score = Column(Float, comment="一致性分数")
    tool_called = Column(JSON, comment="调用的工具列表（摘要）")

    # 时间戳
    started_at = Column(DateTime, comment="开始执行时间")
    ended_at = Column(DateTime, comment="结束时间")
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment="更新时间")

    def __repr__(self):
        return f"<AgentRun(id={self.id}, stage={self.stage}, status={self.status})>"
