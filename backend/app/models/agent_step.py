"""Agent Step model for fine-grained execution tracking."""

from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, DateTime, JSON, ForeignKey
from ..db.base import Base


class AgentStep(Base):
    """Agent 单步执行记录，比 AgentRun 更细粒度。"""

    __tablename__ = "agent_steps"

    id = Column(String(36), primary_key=True)
    agent_run_id = Column(String(36), ForeignKey("agent_runs.id"), nullable=False, index=True)
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False, index=True)
    step_type = Column(String(50), nullable=False)  # retrieval/llm_call/tool_call/post_processing
    step_order = Column(Integer, nullable=False)  # 步骤顺序
    node_name = Column(String(100))  # 节点名称（如 retrieve_evidence, generate_sections）
    input_json = Column(JSON)  # 输入参数
    output_json = Column(JSON)  # 输出结果
    status = Column(String(20), default="pending")  # pending/running/completed/failed
    error_message = Column(Text)
    latency_ms = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)
