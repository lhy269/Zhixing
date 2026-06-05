"""
ConversationTurn 数据模型

保存用户和 Agent 的对话记录。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON
from ..db.base import Base


class ConversationTurn(Base):
    """对话记录"""

    __tablename__ = "conversation_turns"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 关联
    workspace_id = Column(String(36), nullable=False, index=True)
    paper_id = Column(String(36), nullable=True, index=True)
    agent_run_id = Column(String(36), nullable=True, index=True)

    # 对话信息
    role = Column(String(20), nullable=False, comment="user / assistant")
    content = Column(Text, nullable=False, comment="对话内容")
    stage = Column(String(50), comment="当前阶段：chat/search/index/qa/planning")

    # 元数据
    metadata_json = Column(JSON, comment="元数据（intent, tool_called 等）")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")

    def __repr__(self):
        return f"<ConversationTurn(id={self.id}, role={self.role}, stage={self.stage})>"
