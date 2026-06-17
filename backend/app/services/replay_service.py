"""
Replay Service

实现 Agent 运行轨迹的回放功能。
"""

import logging
from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session

from ..repositories.agent_run_repo import AgentRunRepository
from ..repositories.agent_trace_repo import AgentStepRepository, RetrievalTraceRepository

logger = logging.getLogger(__name__)


class ReplayService:
    """回放 Agent 运行轨迹。"""

    def __init__(self, db: Session):
        """
        初始化回放服务。

        Args:
            db: 数据库会话
        """
        self.db = db
        self.run_repo = AgentRunRepository(db)
        self.step_repo = AgentStepRepository(db)
        self.trace_repo = RetrievalTraceRepository(db)

    def get_run_trace(self, agent_run_id: str) -> Dict[str, Any]:
        """
        获取运行轨迹。

        Args:
            agent_run_id: Agent 运行 ID

        Returns:
            {
                "run": dict,
                "steps": list[dict],
                "retrieval_traces": list[dict],
                "timeline": list[dict],
            }
        """
        logger.info(f"获取运行轨迹: run_id={agent_run_id}")

        # 1. 获取 AgentRun
        run = self.run_repo.get_by_id(agent_run_id)
        if not run:
            return {
                "run": None,
                "steps": [],
                "retrieval_traces": [],
                "timeline": [],
                "error": f"AgentRun 不存在: {agent_run_id}",
            }

        run_data = {
            "id": run.id,
            "workspace_id": run.workspace_id,
            "stage": run.stage,
            "intent": run.intent,
            "input_message": run.input_message,
            "output_response": run.output_response,
            "status": run.status,
            "error_message": run.error_message,
            "reasoning_summary": run.reasoning_summary,
            "consistency_score": run.consistency_score,
            "tool_called": run.tool_called,
            "started_at": str(run.started_at) if run.started_at else None,
            "ended_at": str(run.ended_at) if run.ended_at else None,
            "created_at": str(run.created_at) if run.created_at else None,
        }

        # 2. 获取 AgentSteps
        steps = self.step_repo.get_by_agent_run(agent_run_id)
        steps_data = []
        for step in steps:
            steps_data.append({
                "id": step.id,
                "agent_run_id": step.agent_run_id,
                "step_type": step.step_type,
                "step_order": step.step_order,
                "node_name": step.node_name,
                "input_json": step.input_json,
                "output_json": step.output_json,
                "status": step.status,
                "error_message": step.error_message,
                "latency_ms": step.latency_ms,
                "created_at": str(step.created_at) if step.created_at else None,
            })

        # 3. 获取 RetrievalTraces
        traces = self.trace_repo.get_by_agent_run(agent_run_id)
        traces_data = []
        for trace in traces:
            traces_data.append({
                "id": trace.id,
                "agent_run_id": trace.agent_run_id,
                "agent_step_id": trace.agent_step_id,
                "query": trace.query,
                "filters_json": trace.filters_json,
                "top_k": trace.top_k,
                "collection_name": trace.collection_name,
                "results_count": trace.results_count,
                "evidence_pack_json": trace.evidence_pack_json,
                "latency_ms": trace.latency_ms,
                "created_at": str(trace.created_at) if trace.created_at else None,
            })

        # 4. 构建时间线
        timeline = self._build_timeline(run, steps, traces)

        return {
            "run": run_data,
            "steps": steps_data,
            "retrieval_traces": traces_data,
            "timeline": timeline,
        }

    def compare_runs(self, run_id_1: str, run_id_2: str) -> Dict[str, Any]:
        """
        对比两次运行。

        Args:
            run_id_1: 第一次运行 ID
            run_id_2: 第二次运行 ID

        Returns:
            {
                "run_1": dict,
                "run_2": dict,
                "diff": dict,
            }
        """
        trace_1 = self.get_run_trace(run_id_1)
        trace_2 = self.get_run_trace(run_id_2)

        if not trace_1["run"] or not trace_2["run"]:
            return {
                "run_1": trace_1["run"],
                "run_2": trace_2["run"],
                "diff": {},
                "error": "一个或两个运行不存在",
            }

        # 对比关键指标
        diff = {
            "status": {
                "run_1": trace_1["run"]["status"],
                "run_2": trace_2["run"]["status"],
                "changed": trace_1["run"]["status"] != trace_2["run"]["status"],
            },
            "steps_count": {
                "run_1": len(trace_1["steps"]),
                "run_2": len(trace_2["steps"]),
                "changed": len(trace_1["steps"]) != len(trace_2["steps"]),
            },
            "traces_count": {
                "run_1": len(trace_1["retrieval_traces"]),
                "run_2": len(trace_2["retrieval_traces"]),
                "changed": len(trace_1["retrieval_traces"]) != len(trace_2["retrieval_traces"]),
            },
        }

        # 对比延迟
        if trace_1["run"]["started_at"] and trace_1["run"]["ended_at"] and \
           trace_2["run"]["started_at"] and trace_2["run"]["ended_at"]:
            try:
                from datetime import datetime
                start_1 = datetime.fromisoformat(trace_1["run"]["started_at"])
                end_1 = datetime.fromisoformat(trace_1["run"]["ended_at"])
                start_2 = datetime.fromisoformat(trace_2["run"]["started_at"])
                end_2 = datetime.fromisoformat(trace_2["run"]["ended_at"])

                latency_1 = (end_1 - start_1).total_seconds() * 1000
                latency_2 = (end_2 - start_2).total_seconds() * 1000

                diff["latency_ms"] = {
                    "run_1": int(latency_1),
                    "run_2": int(latency_2),
                    "changed": abs(latency_1 - latency_2) > 100,  # 超过 100ms 视为变化
                }
            except Exception:
                pass

        return {
            "run_1": trace_1["run"],
            "run_2": trace_2["run"],
            "diff": diff,
        }

    def _build_timeline(self, run, steps, traces) -> List[Dict[str, Any]]:
        """构建时间线。"""
        timeline = []

        # 添加开始事件
        if run.started_at:
            timeline.append({
                "type": "run_start",
                "timestamp": str(run.started_at),
                "data": {"run_id": run.id, "stage": run.stage},
            })

        # 添加步骤事件
        for step in steps:
            if step.created_at:
                timeline.append({
                    "type": "step",
                    "timestamp": str(step.created_at),
                    "data": {
                        "step_id": step.id,
                        "step_type": step.step_type,
                        "node_name": step.node_name,
                        "status": step.status,
                    },
                })

        # 添加检索追踪事件
        for trace in traces:
            if trace.created_at:
                timeline.append({
                    "type": "retrieval",
                    "timestamp": str(trace.created_at),
                    "data": {
                        "trace_id": trace.id,
                        "query": trace.query,
                        "results_count": trace.results_count,
                    },
                })

        # 添加结束事件
        if run.ended_at:
            timeline.append({
                "type": "run_end",
                "timestamp": str(run.ended_at),
                "data": {"run_id": run.id, "status": run.status},
            })

        # 按时间排序
        timeline.sort(key=lambda x: x["timestamp"])

        return timeline


# 全局实例
# replay_service = ReplayService(db)
