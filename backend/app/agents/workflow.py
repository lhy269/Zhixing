"""
Agentic RAG Workflow

串联 plan → retrieve → verify → generate → check citations 五个节点，
记录完整的 AgentRun + AgentStep trace。
"""

import uuid
import time
import logging
from typing import Dict, Any, List, Optional

from .nodes.query_planner import QueryPlannerNode
from .nodes.evidence_retriever import EvidenceRetrieverNode
from .nodes.evidence_verifier import EvidenceVerifierNode
from .nodes.citation_checker import CitationCheckerNode

logger = logging.getLogger(__name__)


class AgenticRAGWorkflow:
    """
    显式 Agentic RAG 工作流。

    ```text
    QA/Report Request
    → ① plan_query
    → ② retrieve_evidence
    → ③ verify_evidence_sufficiency
    → ④ generate_answer (only if sufficient)
    → ⑤ verify_citations
    → final_response
    ```
    """

    # LLM 生成 prompt
    QA_PROMPT = """你是一个知识助手。基于以下证据回答用户的问题。

## 证据

{evidence_text}

## 用户问题

{question}

## 要求
1. 每个事实性结论必须引用来源 [E1] [E2] 等
2. 证据不足时回答"根据现有资料，无法回答此问题"
3. 不要编造证据中没有的信息
4. 回答简洁准确有条理"""

    REPORT_PROMPT = """你是一个报告撰写助手。基于以下证据撰写汇报内容。

## 证据

{evidence_text}

## 汇报要求

{requirements}

## 要求
1. 每个关键事实必须引用来源 [E1] [E2] 等
2. 使用正式、专业的汇报语言
3. 结构清晰，分段组织
4. 证据不支持的不要编造"""

    def __init__(self, vector_store, db_session_factory=None, llm_client=None):
        self.vector_store = vector_store
        self._db_factory = db_session_factory
        self._llm = llm_client or self._get_llm()

        self.planner = QueryPlannerNode(db_session_factory)
        self.retriever = EvidenceRetrieverNode(vector_store, db_session_factory)
        self.verifier = EvidenceVerifierNode(db_session_factory)
        self.citation_checker = CitationCheckerNode(db_session_factory)

    @staticmethod
    def _get_llm():
        from ..core.llm import llm_client
        return llm_client

    def run(
        self,
        question: str,
        workspace_id: str = "default",
        source_ids: Optional[List[str]] = None,
        requirements: str = "",
        top_k: int = 10,
        use_hierarchical: bool = False,
        db_session=None,
    ) -> Dict[str, Any]:
        """
        执行完整的 Agentic RAG Workflow。

        Args:
            question: 用户问题
            workspace_id: 工作区 ID
            source_ids: 限定知识源
            requirements: 额外要求（报告场景）
            top_k: 检索数量
            use_hierarchical: 是否启用三段式 hierarchical
            db_session: 数据库会话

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
        agent_run_id = str(uuid.uuid4())
        started = time.time()
        steps = []

        # 创建 AgentRun 记录
        self._create_agent_run(agent_run_id, workspace_id, question, db_session)

        step_order = 0

        # ① Query Planning
        plan_input = {"question": question, "requirements": requirements}
        plan_result = self.planner.execute(agent_run_id, workspace_id, step_order + 1, plan_input, db_session)
        step_order += 1
        steps.append({"node": "query_planner", **plan_result})
        queries = plan_result["output"].get("queries", [question])

        # ② Evidence Retrieval
        retrieve_input = {
            "queries": queries,
            "source_ids": source_ids,
            "top_k": top_k,
            "use_hierarchical": use_hierarchical,
        }
        retrieve_result = self.retriever.execute(agent_run_id, workspace_id, step_order + 1, retrieve_input, db_session)
        step_order += 1
        steps.append({"node": "evidence_retriever", **retrieve_result})

        if retrieve_result["status"] == "failed":
            self._fail_run(agent_run_id, retrieve_result["output"].get("error", "retrieval failed"), db_session)
            return self._build_response(agent_run_id, "检索失败", {}, {}, steps, started)

        evidence_pack = retrieve_result["output"].get("evidence_pack", {})

        # ③ Evidence Verification
        verify_input = {"evidence_pack": evidence_pack}
        verify_result = self.verifier.execute(agent_run_id, workspace_id, step_order + 1, verify_input, db_session)
        step_order += 1
        steps.append({"node": "evidence_verifier", **verify_result})
        gate_verdict = verify_result["output"].get("verdict", "unknown")

        # ④ Generate Answer (gate check)
        if gate_verdict != "sufficient":
            answer = f"根据现有资料，无法回答此问题。{verify_result['output'].get('reason', '')}"
            self._complete_run(agent_run_id, answer, steps, started, db_session)
            return self._build_response(agent_run_id, answer, evidence_pack, {}, steps, started)

        # 构建 context
        evidence_text = self._format_evidence(evidence_pack.get("items", []))
        if requirements:
            prompt = self.REPORT_PROMPT.format(evidence_text=evidence_text, requirements=requirements)
        else:
            prompt = self.QA_PROMPT.format(evidence_text=evidence_text, question=question)

        try:
            answer = self._llm.chat(messages=[{"role": "user", "content": prompt}], max_tokens=2000, temperature=0.3)
        except Exception as e:
            answer = f"生成回答失败: {str(e)}"

        # Record generation step
        gen_step_id = str(uuid.uuid4())
        steps.append({"node": "generate_answer", "step_id": gen_step_id, "status": "completed" if answer else "failed"})

        # ⑤ Citation Check
        citation_input = {"answer": answer, "evidence_pack": evidence_pack}
        citation_result = self.citation_checker.execute(agent_run_id, workspace_id, step_order + 1, citation_input, db_session)
        step_order += 1
        steps.append({"node": "citation_checker", **citation_result})

        # Build citation map
        citation_map = self._build_citation_map(answer, evidence_pack)

        # Complete AgentRun
        self._complete_run(agent_run_id, answer, steps, started, db_session)

        return self._build_response(agent_run_id, answer, evidence_pack, citation_map, steps, started)

    def _format_evidence(self, items: List[Dict]) -> str:
        parts = []
        for item in items:
            eid = item.get("evidence_id", "")
            title = item.get("source_title", "")
            section = item.get("section_title", "")
            text = item.get("text", "")
            header = f"[{eid}]"
            if section:
                header += f" ({section})"
            parts.append(f"{header}\n{text}")
        return "\n\n".join(parts)

    def _build_citation_map(self, answer, evidence_pack):
        import re
        found = set(re.findall(r'\[(E\d+)\]', answer))
        valid = {item.get("evidence_id", "") for item in evidence_pack.get("items", [])}
        return {"answer": sorted(found & valid)}

    def _create_agent_run(self, run_id, workspace_id, question, db_session):
        try:
            if db_session is None:
                return
            from ..models.agent_run import AgentRun
            run = AgentRun(
                id=run_id,
                workspace_id=workspace_id,
                stage="qa",
                intent="knowledge_qa",
                input_message=question,
                status="running",
            )
            db_session.add(run)
            db_session.commit()
        except Exception as e:
            logger.warning(f"Failed to create AgentRun: {e}")

    def _complete_run(self, run_id, answer, steps, started, db_session):
        try:
            if db_session is None:
                return
            from ..repositories.agent_run_repo import AgentRunRepository
            repo = AgentRunRepository(db_session)
            latency = int((time.time() - started) * 1000)
            repo.update(run_id, output_response=answer, status="completed")
            db_session.commit()
        except Exception as e:
            logger.warning(f"Failed to complete AgentRun: {e}")

    def _fail_run(self, run_id, error, db_session):
        try:
            if db_session is None:
                return
            from ..repositories.agent_run_repo import AgentRunRepository
            repo = AgentRunRepository(db_session)
            repo.fail(run_id, error)
            db_session.commit()
        except Exception as e:
            logger.warning(f"Failed to fail AgentRun: {e}")

    def _build_response(self, agent_run_id, answer, evidence_pack, citation_map, steps, started):
        return {
            "success": True,
            "agent_run_id": agent_run_id,
            "answer": answer,
            "evidence_pack": evidence_pack,
            "citation_map": citation_map,
            "retrieved_chunks": len(evidence_pack.get("items", [])),
            "steps": steps,
            "total_latency_ms": int((time.time() - started) * 1000),
        }
