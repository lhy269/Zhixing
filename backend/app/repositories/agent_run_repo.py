"""
AgentRun Repository

Agent 运行记录数据库操作。
"""

from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from ..models.agent_run import AgentRun


class AgentRunRepository:
    """Agent 运行记录仓库"""

    # 状态枚举
    STATUS_PENDING = "pending"
    STATUS_RUNNING = "running"
    STATUS_COMPLETED = "completed"
    STATUS_FAILED = "failed"

    def __init__(self, db: Session):
        self.db = db

    def create(self, agent_run: AgentRun) -> AgentRun:
        """创建运行记录（状态为 pending）"""
        agent_run.status = self.STATUS_PENDING
        self.db.add(agent_run)
        self.db.flush()
        return agent_run

    def get_by_id(self, run_id: str) -> Optional[AgentRun]:
        """根据 ID 获取运行记录"""
        return self.db.query(AgentRun).filter(AgentRun.id == run_id).first()

    def get_by_workspace(
        self,
        workspace_id: str,
        page: int = 1,
        page_size: int = 20,
        stage: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[AgentRun]:
        """获取工作区的运行记录"""
        query = self.db.query(AgentRun).filter(
            AgentRun.workspace_id == workspace_id
        )

        if stage:
            query = query.filter(AgentRun.stage == stage)
        if status:
            query = query.filter(AgentRun.status == status)

        return (
            query.order_by(AgentRun.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

    def count_by_workspace(
        self,
        workspace_id: str,
        stage: Optional[str] = None,
        status: Optional[str] = None,
    ) -> int:
        """统计工作区的运行记录数"""
        query = self.db.query(AgentRun).filter(
            AgentRun.workspace_id == workspace_id
        )

        if stage:
            query = query.filter(AgentRun.stage == stage)
        if status:
            query = query.filter(AgentRun.status == status)

        return query.count()

    def update(self, run_id: str, **kwargs) -> Optional[AgentRun]:
        """更新运行记录"""
        agent_run = self.get_by_id(run_id)
        if not agent_run:
            return None

        for key, value in kwargs.items():
            if hasattr(agent_run, key):
                setattr(agent_run, key, value)

        self.db.flush()
        return agent_run

    def started(self, run_id: str) -> Optional[AgentRun]:
        """标记运行开始"""
        return self.update(
            run_id,
            status=self.STATUS_RUNNING,
            started_at=datetime.utcnow(),
        )

    def complete(
        self,
        run_id: str,
        output_response: str,
        tool_called: List[str] = None,
        reasoning_summary: str = None,
        consistency_score: float = None,
    ) -> Optional[AgentRun]:
        """标记运行完成"""
        update_data = {
            "output_response": output_response,
            "status": self.STATUS_COMPLETED,
            "ended_at": datetime.utcnow(),
            "tool_called": tool_called or [],
        }
        if reasoning_summary:
            update_data["reasoning_summary"] = reasoning_summary
        if consistency_score is not None:
            update_data["consistency_score"] = consistency_score
        return self.update(run_id, **update_data)

    def fail(self, run_id: str, error_message: str) -> Optional[AgentRun]:
        """标记运行失败"""
        return self.update(
            run_id,
            error_message=error_message,
            status=self.STATUS_FAILED,
            ended_at=datetime.utcnow(),
        )
