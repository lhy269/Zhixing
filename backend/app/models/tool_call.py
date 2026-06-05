"""
ToolCall 数据模型

保存工具调用记录。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, Integer, JSON
from ..db.base import Base


class ToolCall(Base):
    """工具调用记录"""

    __tablename__ = "tool_calls"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 关联
    agent_run_id = Column(String(36), nullable=False, index=True)

    # 工具信息
    tool_name = Column(String(100), nullable=False, comment="工具名称")
    tool_input = Column(JSON, comment="工具输入参数")
    tool_output = Column(JSON, comment="工具输出结果")

    # 状态：pending / running / completed / failed
    status = Column(String(20), default="pending", comment="pending/running/completed/failed")
    error_message = Column(Text, comment="错误信息")

    # 性能
    latency_ms = Column(Integer, comment="执行耗时（毫秒）")

    # 时间戳
    started_at = Column(DateTime, comment="开始执行时间")
    ended_at = Column(DateTime, comment="结束时间")
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")

    def __repr__(self):
        return f"<ToolCall(id={self.id}, tool_name={self.tool_name}, status={self.status})>"
