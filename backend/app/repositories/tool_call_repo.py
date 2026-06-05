"""
ToolCall Repository

工具调用记录数据库操作。
"""

from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from ..models.tool_call import ToolCall


class ToolCallRepository:
    """工具调用记录仓库"""

    # 状态枚举
    STATUS_PENDING = "pending"
    STATUS_RUNNING = "running"
    STATUS_COMPLETED = "completed"
    STATUS_FAILED = "failed"

    def __init__(self, db: Session):
        self.db = db

    def create(self, tool_call: ToolCall) -> ToolCall:
        """创建工具调用记录（状态为 running）"""
        tool_call.status = self.STATUS_RUNNING
        tool_call.started_at = datetime.utcnow()
        self.db.add(tool_call)
        self.db.flush()
        return tool_call

    def get_by_id(self, call_id: str) -> Optional[ToolCall]:
        """根据 ID 获取工具调用记录"""
        return self.db.query(ToolCall).filter(ToolCall.id == call_id).first()

    def get_by_agent_run(self, agent_run_id: str) -> List[ToolCall]:
        """获取 Agent 运行的所有工具调用"""
        return (
            self.db.query(ToolCall)
            .filter(ToolCall.agent_run_id == agent_run_id)
            .order_by(ToolCall.created_at.asc())
            .all()
        )

    def update(self, call_id: str, **kwargs) -> Optional[ToolCall]:
        """更新工具调用记录"""
        tool_call = self.get_by_id(call_id)
        if not tool_call:
            return None

        for key, value in kwargs.items():
            if hasattr(tool_call, key):
                setattr(tool_call, key, value)

        self.db.flush()
        return tool_call

    def complete(
        self,
        call_id: str,
        tool_output: dict,
        latency_ms: int,
    ) -> Optional[ToolCall]:
        """标记工具调用完成"""
        return self.update(
            call_id,
            tool_output=tool_output,
            status=self.STATUS_COMPLETED,
            ended_at=datetime.utcnow(),
            latency_ms=latency_ms,
        )

    def fail(self, call_id: str, error_message: str, latency_ms: int) -> Optional[ToolCall]:
        """标记工具调用失败"""
        return self.update(
            call_id,
            error_message=error_message,
            status=self.STATUS_FAILED,
            ended_at=datetime.utcnow(),
            latency_ms=latency_ms,
        )
