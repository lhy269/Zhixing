"""Retrieval Trace model for RAG retrieval tracking."""

from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, DateTime, JSON, ForeignKey
from ..db.base import Base


class RetrievalTrace(Base):
    """RAG 检索过程的详细记录。"""

    __tablename__ = "retrieval_traces"

    id = Column(String(36), primary_key=True)
    agent_run_id = Column(String(36), ForeignKey("agent_runs.id"), nullable=False, index=True)
    agent_step_id = Column(String(36), ForeignKey("agent_steps.id"), nullable=True, index=True)
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False, index=True)
    query = Column(Text, nullable=False)
    filters_json = Column(JSON)  # 过滤条件
    top_k = Column(Integer)
    collection_name = Column(String(100))
    results_count = Column(Integer)  # 返回结果数量
    evidence_pack_json = Column(JSON)  # 完整的 evidence pack
    latency_ms = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)
