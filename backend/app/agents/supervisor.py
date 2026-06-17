"""
Supervisor

调度层，负责接收用户请求、识别意图、选择工具、执行推理和返回结果。
"""

import uuid
import logging
from typing import Dict, Any, List, Optional
from pydantic import BaseModel
from .intent_router import intent_router
from .react_agent import react_agent, ReActResult
from .consistency_checker import consistency_checker, ConsistencyResult

logger = logging.getLogger(__name__)


class SupervisorResult(BaseModel):
    """Supervisor 执行结果"""
    success: bool
    response: str
    intent: str
    tool_called: List[str] = []
    tool_results: List[Dict] = []
    reasoning_summary: str = ""
    consistency_score: float = 1.0
    agent_run_id: Optional[str] = None


class Supervisor:
    """Supervisor 调度层"""

    def __init__(self):
        self.intent_router = intent_router
        self.react_agent = react_agent
        self.consistency_checker = consistency_checker

    def run(
        self,
        message: str,
        workspace_id: str = "default",
        context: Dict = None,
        paper_id: str = None,
    ) -> SupervisorResult:
        """
        执行调度

        Args:
            message: 用户输入
            workspace_id: 工作区 ID
            context: 上下文信息
            paper_id: 论文 ID（可选）

        Returns:
            SupervisorResult: 执行结果
        """
        # 0. 创建 AgentRun 记录
        agent_run_id = self._create_agent_run(workspace_id, message)

        # 0.1 保存用户消息
        self._save_conversation_turn(
            workspace_id=workspace_id,
            paper_id=paper_id,
            agent_run_id=agent_run_id,
            role="user",
            content=message,
            stage="chat",
        )

        try:
            # 1. 意图识别
            intent_result = self.intent_router.identify_with_confidence(message)
            intent = intent_result["intent"]

            # 2. 执行推理（带自我一致性）
            consistency_result = self.consistency_checker.check(
                message, intent, context, agent_run_id=agent_run_id
            )

            # 3. 更新 AgentRun 记录
            self._complete_agent_run(
                agent_run_id,
                response=consistency_result.best_result.response,
                intent=intent,
                tool_called=consistency_result.best_result.tool_called,
                reasoning_summary=consistency_result.reasoning_summary,
                consistency_score=consistency_result.consensus_score,
            )

            # 3.1 保存 Agent 响应
            self._save_conversation_turn(
                workspace_id=workspace_id,
                paper_id=paper_id,
                agent_run_id=agent_run_id,
                role="assistant",
                content=consistency_result.best_result.response,
                stage="chat",
                metadata_json={
                    "intent": intent,
                    "tool_called": consistency_result.best_result.tool_called,
                    "consistency_score": consistency_result.consensus_score,
                },
            )

            # 4. 构建返回结果
            return SupervisorResult(
                success=consistency_result.success,
                response=consistency_result.best_result.response,
                intent=intent,
                tool_called=consistency_result.best_result.tool_called,
                tool_results=consistency_result.best_result.tool_results,
                reasoning_summary=consistency_result.reasoning_summary,
                consistency_score=consistency_result.consensus_score,
                agent_run_id=agent_run_id,
            )

        except Exception as e:
            # 失败时更新 AgentRun 记录
            self._fail_agent_run(agent_run_id, str(e))
            raise

    def _create_agent_run(self, workspace_id: str, message: str) -> str:
        """创建 AgentRun 记录"""
        try:
            from ..db.session import SessionLocal
            from ..models.agent_run import AgentRun
            from ..repositories.agent_run_repo import AgentRunRepository

            db = SessionLocal()
            agent_run_repo = AgentRunRepository(db)

            agent_run = AgentRun(
                id=str(uuid.uuid4()),
                workspace_id=workspace_id,
                stage="chat",
                input_message=message,
            )
            agent_run_repo.create(agent_run)
            agent_run_repo.started(agent_run.id)
            db.commit()
            run_id = agent_run.id
            db.close()

            logger.info(f"Created AgentRun: {run_id}")
            return run_id

        except Exception as e:
            logger.warning(f"Failed to create AgentRun: {e}")
            return None

    def _complete_agent_run(
        self,
        agent_run_id: str,
        response: str,
        intent: str,
        tool_called: List[str],
        reasoning_summary: str,
        consistency_score: float,
    ):
        """完成 AgentRun 记录"""
        if not agent_run_id:
            return

        try:
            from ..db.session import SessionLocal
            from ..repositories.agent_run_repo import AgentRunRepository

            db = SessionLocal()
            agent_run_repo = AgentRunRepository(db)

            agent_run_repo.update(
                agent_run_id,
                output_response=response,
                intent=intent,
                tool_called=tool_called,
                reasoning_summary=reasoning_summary,
                consistency_score=consistency_score,
                status="completed",
            )
            db.commit()
            db.close()

            logger.info(f"Completed AgentRun: {agent_run_id}")

        except Exception as e:
            logger.warning(f"Failed to complete AgentRun: {e}")

    def _fail_agent_run(self, agent_run_id: str, error_message: str):
        """标记 AgentRun 失败"""
        if not agent_run_id:
            return

        try:
            from ..db.session import SessionLocal
            from ..repositories.agent_run_repo import AgentRunRepository

            db = SessionLocal()
            agent_run_repo = AgentRunRepository(db)

            agent_run_repo.fail(agent_run_id, error_message)
            db.commit()
            db.close()

            logger.info(f"Failed AgentRun: {agent_run_id}")

        except Exception as e:
            logger.warning(f"Failed to mark AgentRun as failed: {e}")

    def _save_conversation_turn(
        self,
        workspace_id: str,
        role: str,
        content: str,
        paper_id: str = None,
        agent_run_id: str = None,
        stage: str = None,
        metadata_json: Dict = None,
    ):
        """保存对话记录"""
        from ..db.session import SessionLocal
        from ..models.conversation_turn import ConversationTurn
        from ..repositories.conversation_turn_repo import ConversationTurnRepository

        db = SessionLocal()
        try:
            turn_repo = ConversationTurnRepository(db)

            turn = ConversationTurn(
                id=str(uuid.uuid4()),
                workspace_id=workspace_id,
                paper_id=paper_id,
                agent_run_id=agent_run_id,
                role=role,
                content=content,
                stage=stage,
                metadata_json=metadata_json,
            )
            turn_repo.create(turn)
            db.commit()

            logger.info(f"Saved conversation turn: {turn.id} (role={role})")

        except Exception as e:
            db.rollback()
            logger.warning(f"Failed to save conversation turn: {e}")
        finally:
            db.close()

    def run_with_details(self, message: str, workspace_id: str = "default", context: Dict = None) -> Dict[str, Any]:
        """
        执行调度（返回详细信息）

        Args:
            message: 用户输入
            workspace_id: 工作区 ID
            context: 上下文信息

        Returns:
            Dict: 详细执行结果
        """
        # 0. 创建 AgentRun 记录
        agent_run_id = self._create_agent_run(workspace_id, message)

        try:
            # 1. 意图识别
            intent_result = self.intent_router.identify_with_confidence(message)

            # 2. 执行推理（带自我一致性）
            consistency_result = self.consistency_checker.check(
                message, intent_result["intent"], context, agent_run_id=agent_run_id
            )

            # 3. 更新 AgentRun 记录
            self._complete_agent_run(
                agent_run_id,
                response=consistency_result.best_result.response,
                intent=intent_result["intent"],
                tool_called=consistency_result.best_result.tool_called,
                reasoning_summary=consistency_result.reasoning_summary,
                consistency_score=consistency_result.consensus_score,
            )

            # 4. 构建返回结果
            return {
                "success": consistency_result.success,
                "response": consistency_result.best_result.response,
                "intent": intent_result["intent"],
                "intent_confidence": intent_result["confidence"],
                "intent_keyword": intent_result.get("matched_keyword"),
                "tool_called": consistency_result.best_result.tool_called,
                "tool_results": consistency_result.best_result.tool_results,
                "reasoning_summary": consistency_result.reasoning_summary,
                "consistency_score": consistency_result.consensus_score,
                "candidates_count": len(consistency_result.candidates),
                "agent_run_id": agent_run_id,
            }

        except Exception as e:
            # 失败时更新 AgentRun 记录
            self._fail_agent_run(agent_run_id, str(e))
            raise


    def run_qa_workflow(
        self,
        question: str,
        workspace_id: str = "default",
        source_ids: list = None,
        requirements: str = "",
        top_k: int = 10,
        use_hierarchical: bool = False,
    ) -> Dict[str, Any]:
        """
        通过显式 Agentic RAG Workflow 执行 QA。

        走 plan → retrieve → verify → generate → check citations 全流程。

        Args:
            question: 用户问题
            workspace_id: 工作区 ID
            source_ids: 限定知识源
            requirements: 额外要求
            top_k: 检索数量
            use_hierarchical: 是否启用三段式 hierarchical

        Returns:
            {
                "success": bool,
                "agent_run_id": str,
                "answer": str,
                "evidence_pack": dict,
                "citation_map": dict,
                "gate_verdict": str,
                "steps": list[dict],
                "total_latency_ms": int,
            }
        """
        from ..db.session import SessionLocal
        from ..core.vector_store_factory import get_vector_store
        from .workflow import AgenticRAGWorkflow

        db = SessionLocal()
        try:
            vector_store = get_vector_store()
            workflow = AgenticRAGWorkflow(
                vector_store=vector_store,
                db_session_factory=SessionLocal,
            )
            result = workflow.run(
                question=question,
                workspace_id=workspace_id,
                source_ids=source_ids,
                requirements=requirements,
                top_k=top_k,
                use_hierarchical=use_hierarchical,
                db_session=db,
            )
            return result
        finally:
            db.close()


# 创建全局实例
supervisor = Supervisor()
