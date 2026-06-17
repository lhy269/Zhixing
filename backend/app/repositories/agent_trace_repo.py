"""Repository for agent step and retrieval trace records."""

from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.agent_step import AgentStep
from ..models.retrieval_trace import RetrievalTrace


class AgentStepRepository:
    """Database operations for agent steps."""

    def __init__(self, db: Session):
        self.db = db

    def create(self, data) -> AgentStep:
        """
        创建 AgentStep

        Args:
            data: dict 或 AgentStep 对象
        """
        if isinstance(data, AgentStep):
            step = data
        else:
            step = AgentStep(**data)
        self.db.add(step)
        self.db.flush()
        return step

    def get_by_id(self, step_id: str) -> Optional[AgentStep]:
        """按 ID 查询"""
        return self.db.query(AgentStep).filter(AgentStep.id == step_id).first()

    def get_by_agent_run(self, agent_run_id: str) -> List[AgentStep]:
        """获取指定 AgentRun 的所有步骤"""
        return (
            self.db.query(AgentStep)
            .filter(AgentStep.agent_run_id == agent_run_id)
            .order_by(AgentStep.step_order.asc())
            .all()
        )

    def update_status(
        self,
        step_id: str,
        status: str,
        output_json: dict = None,
        error: str = None,
        latency_ms: int = None,
    ) -> Optional[AgentStep]:
        """更新步骤状态"""
        step = self.get_by_id(step_id)
        if not step:
            return None

        step.status = status
        if output_json is not None:
            step.output_json = output_json
        if error is not None:
            step.error_message = error
        if latency_ms is not None:
            step.latency_ms = latency_ms

        self.db.flush()
        return step


class RetrievalTraceRepository:
    """Database operations for retrieval traces."""

    def __init__(self, db: Session):
        self.db = db

    def create(self, data) -> RetrievalTrace:
        """
        创建 RetrievalTrace

        Args:
            data: dict 或 RetrievalTrace 对象
        """
        if isinstance(data, RetrievalTrace):
            trace = data
        else:
            trace = RetrievalTrace(**data)
        self.db.add(trace)
        self.db.flush()
        return trace

    def get_by_id(self, trace_id: str) -> Optional[RetrievalTrace]:
        """按 ID 查询"""
        return self.db.query(RetrievalTrace).filter(RetrievalTrace.id == trace_id).first()

    def get_by_agent_run(self, agent_run_id: str) -> List[RetrievalTrace]:
        """获取指定 AgentRun 的所有检索追踪"""
        return (
            self.db.query(RetrievalTrace)
            .filter(RetrievalTrace.agent_run_id == agent_run_id)
            .order_by(RetrievalTrace.created_at.asc())
            .all()
        )

    def get_by_workspace(
        self,
        workspace_id: str,
        limit: int = 50,
    ) -> List[RetrievalTrace]:
        """获取指定工作区的检索追踪"""
        return (
            self.db.query(RetrievalTrace)
            .filter(RetrievalTrace.workspace_id == workspace_id)
            .order_by(RetrievalTrace.created_at.desc())
            .limit(limit)
            .all()
        )
