"""
Workflow Node 基类

统一 AgentStep 记录：每个 node 执行时创建 AgentStep，
记录 input/output/status/latency_ms，不保存原始 CoT。
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import time
import uuid
import logging

logger = logging.getLogger(__name__)


class WorkflowNode(ABC):
    """工作流节点基类。每个节点执行时自动记录 AgentStep。"""

    node_name: str = "base_node"
    step_type: str = "processing"

    def __init__(self, db_session_factory=None):
        self._db_factory = db_session_factory

    def execute(
        self,
        agent_run_id: str,
        workspace_id: str,
        step_order: int,
        input_data: Dict[str, Any],
        db_session=None,
    ) -> Dict[str, Any]:
        """
        执行节点并记录 AgentStep。

        Returns:
            {"status": "completed"|"failed", "output": dict, "step_id": str, "latency_ms": int}
        """
        step_id = str(uuid.uuid4())
        started = time.time()

        # Proxy 输入（避免全量保存到 input_json）
        safe_input = {
            k: (v[:200] + "..." if isinstance(v, str) and len(v) > 200 else v)
            for k, v in input_data.items()
        }

        try:
            output = self._run(agent_run_id, workspace_id, input_data, db_session)
            latency = int((time.time() - started) * 1000)
            self._record_step(
                step_id, agent_run_id, workspace_id, step_order,
                "completed", safe_input, output, latency, db_session,
            )
            return {
                "status": "completed",
                "output": output,
                "step_id": step_id,
                "latency_ms": latency,
            }
        except Exception as e:
            latency = int((time.time() - started) * 1000)
            logger.error(f"Node {self.node_name} failed: {e}")
            self._record_step(
                step_id, agent_run_id, workspace_id, step_order,
                "failed", safe_input, {"error": str(e)}, latency, db_session,
            )
            return {
                "status": "failed",
                "output": {"error": str(e)},
                "step_id": step_id,
                "latency_ms": latency,
            }

    @abstractmethod
    def _run(
        self,
        agent_run_id: str,
        workspace_id: str,
        input_data: Dict[str, Any],
        db_session=None,
    ) -> Dict[str, Any]:
        """子类实现：节点的具体逻辑。"""
        ...

    def _record_step(
        self, step_id, agent_run_id, workspace_id, step_order,
        status, input_json, output_json, latency_ms, db_session,
    ):
        """写入 AgentStep。"""
        try:
            if db_session is None and self._db_factory:
                db_session = self._db_factory()
                close_after = True
            else:
                close_after = False

            if db_session is None:
                logger.warning("No db_session available for AgentStep recording")
                return

            from ...models.agent_step import AgentStep
            step = AgentStep(
                id=step_id,
                agent_run_id=agent_run_id,
                workspace_id=workspace_id,
                step_type=self.step_type,
                step_order=step_order,
                node_name=self.node_name,
                input_json=input_json,
                output_json=output_json,
                status=status,
                latency_ms=latency_ms,
            )
            db_session.add(step)
            db_session.commit()

            if close_after:
                db_session.close()

        except Exception as e:
            logger.warning(f"Failed to record AgentStep: {e}")
