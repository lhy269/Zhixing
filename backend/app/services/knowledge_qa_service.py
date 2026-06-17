"""
Knowledge QA Service

通用知识问答服务，整合 retrieval + LLM 生成。
写入 AgentRun / AgentStep / RetrievalTrace 实现可观测 RAG。
"""

import re
import uuid
import time
import logging
from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session

from ..models.agent_run import AgentRun
from ..models.agent_step import AgentStep
from ..models.retrieval_trace import RetrievalTrace
from ..repositories.agent_run_repo import AgentRunRepository
from ..repositories.agent_trace_repo import AgentStepRepository, RetrievalTraceRepository
from .knowledge_retrieval_service import KnowledgeRetrievalService
from .evidence_service import build_citation_map

logger = logging.getLogger(__name__)


def _get_llm_client():
    """延迟导入 llm_client，避免模块级别初始化。"""
    from ..core.llm import llm_client
    return llm_client

# QA Prompt 模板
QA_PROMPT_TEMPLATE = """你是一个知识问答助手。请基于以下证据回答用户的问题。

## 证据

{evidence_text}

## 用户问题

{question}

## 回答要求

1. 每个事实性结论必须标注引用来源，格式为 [E1]、[E2] 等
2. 如果证据中没有足够信息，请回答"根据现有资料，无法回答此问题"
3. 不要把模型常识写成资料事实
4. 回答要简洁、准确、有条理

请直接给出回答："""


class KnowledgeQAService:
    """通用知识问答服务，整合 retrieval + LLM 生成，支持完整追踪。"""

    def __init__(self, db: Session, vector_store=None):
        """
        初始化 QA 服务。

        Args:
            db: 数据库会话
            vector_store: VectorStore 实现
        """
        self.db = db

        # 如果未提供 vector_store，使用工厂获取共享实例
        if vector_store is None:
            from ..core.vector_store_factory import get_vector_store
            vector_store = get_vector_store()

        self.retrieval_service = KnowledgeRetrievalService(vector_store, db)
        self.run_repo = AgentRunRepository(db)
        self.step_repo = AgentStepRepository(db)
        self.trace_repo = RetrievalTraceRepository(db)

    def ask(
        self,
        workspace_id: str,
        question: str,
        source_ids: Optional[List[str]] = None,
        top_k: int = 10,
    ) -> Dict[str, Any]:
        """
        执行知识问答，完整追踪运行过程。

        Args:
            workspace_id: 工作区 ID
            question: 用户问题
            source_ids: 限定知识源 ID 列表（可选）
            top_k: 检索数量

        Returns:
            {
                "success": bool,
                "agent_run_id": str,
                "question": str,
                "answer": str,
                "evidence_pack": dict,
                "citation_map": dict,
                "retrieved_chunks": int,
            }
        """
        logger.info(f"开始问答: workspace={workspace_id}, question='{question}'")

        # 0. 创建 AgentRun
        run_id = str(uuid.uuid4())
        agent_run = AgentRun(
            id=run_id,
            workspace_id=workspace_id,
            stage="qa",
            intent="knowledge_qa",
            input_message=question,
            status="running",
        )
        self.run_repo.create(agent_run)
        self.run_repo.started(run_id)
        self.db.commit()

        step_order = 0
        start_time = time.time()

        # 1. 检索步骤 (Retrieval Step)
        step_order += 1
        retrieval_step_id = str(uuid.uuid4())
        retrieval_step = AgentStep(
            id=retrieval_step_id,
            agent_run_id=run_id,
            workspace_id=workspace_id,
            step_type="retrieval",
            step_order=step_order,
            node_name="retrieve_evidence",
            input_json={"query": question, "source_ids": source_ids, "top_k": top_k},
            status="running",
        )
        self.step_repo.create(retrieval_step)
        self.db.commit()

        retrieval_start = time.time()
        try:
            evidence_pack = self.retrieval_service.retrieve(
                query=question,
                workspace_id=workspace_id,
                source_ids=source_ids,
                top_k=top_k,
            )
            retrieval_latency = int((time.time() - retrieval_start) * 1000)

            # 更新检索步骤状态
            self.step_repo.update_status(
                retrieval_step_id,
                status="completed",
                output_json={"results_count": len(evidence_pack.get("items", []))},
                latency_ms=retrieval_latency,
            )

            # 写入 RetrievalTrace
            trace = RetrievalTrace(
                id=str(uuid.uuid4()),
                agent_run_id=run_id,
                agent_step_id=retrieval_step_id,
                workspace_id=workspace_id,
                query=question,
                filters_json={"workspace_id": workspace_id, "source_ids": source_ids},
                top_k=top_k,
                collection_name="knowledge_chunks",
                results_count=len(evidence_pack.get("items", [])),
                evidence_pack_json=evidence_pack,
                latency_ms=retrieval_latency,
            )
            self.trace_repo.create(trace)
            self.db.commit()

        except Exception as e:
            logger.error(f"检索失败: {e}")
            self.step_repo.update_status(
                retrieval_step_id,
                status="failed",
                error=str(e),
                latency_ms=int((time.time() - retrieval_start) * 1000),
            )
            self.run_repo.fail(run_id, f"检索失败: {str(e)}")
            self.db.commit()

            return {
                "success": False,
                "agent_run_id": run_id,
                "question": question,
                "answer": f"检索失败: {str(e)}",
                "evidence_pack": {},
                "citation_map": {},
                "retrieved_chunks": 0,
            }

        items = evidence_pack.get("items", [])
        logger.info(f"检索到 {len(items)} 条证据")

        # 2. 如果无证据，返回提示
        if not items:
            self.run_repo.complete(
                run_id,
                output_response="根据现有资料，无法回答此问题。",
                tool_called=["knowledge_retrieval"],
            )
            self.db.commit()

            return {
                "success": True,
                "agent_run_id": run_id,
                "question": question,
                "answer": "根据现有资料，无法回答此问题。",
                "evidence_pack": evidence_pack,
                "citation_map": {},
                "retrieved_chunks": 0,
            }

        # 3. 生成步骤 (Generation Step)
        step_order += 1
        generation_step_id = str(uuid.uuid4())
        generation_step = AgentStep(
            id=generation_step_id,
            agent_run_id=run_id,
            workspace_id=workspace_id,
            step_type="llm_call",
            step_order=step_order,
            node_name="generate_answer",
            input_json={"question": question, "evidence_count": len(items)},
            status="running",
        )
        self.step_repo.create(generation_step)
        self.db.commit()

        generation_start = time.time()

        # 构建 prompt
        evidence_text = self._format_evidence(items)
        prompt = QA_PROMPT_TEMPLATE.format(
            evidence_text=evidence_text,
            question=question,
        )

        # 调用 LLM 生成回答
        try:
            answer = _get_llm_client().chat(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2000,
                temperature=0.3,
            )
            generation_latency = int((time.time() - generation_start) * 1000)

            # 更新生成步骤状态
            self.step_repo.update_status(
                generation_step_id,
                status="completed",
                output_json={"answer_length": len(answer)},
                latency_ms=generation_latency,
            )

        except Exception as e:
            logger.error(f"LLM 调用失败: {e}")
            generation_latency = int((time.time() - generation_start) * 1000)

            self.step_repo.update_status(
                generation_step_id,
                status="failed",
                error=str(e),
                latency_ms=generation_latency,
            )
            self.run_repo.fail(run_id, f"生成回答失败: {str(e)}")
            self.db.commit()

            return {
                "success": False,
                "agent_run_id": run_id,
                "question": question,
                "answer": f"生成回答失败: {str(e)}",
                "evidence_pack": evidence_pack,
                "citation_map": {},
                "retrieved_chunks": len(items),
            }

        # 4. 解析引用
        citation_map = self._extract_citations(answer, items)

        # 5. 过滤无效引用
        valid_citation_map = build_citation_map(citation_map, evidence_pack)

        # 6. 完成 AgentRun
        total_latency = int((time.time() - start_time) * 1000)
        self.run_repo.complete(
            run_id,
            output_response=answer,
            tool_called=["knowledge_retrieval", "llm_generation"],
            reasoning_summary=f"检索到 {len(items)} 条证据，引用 {len(valid_citation_map)} 条",
        )
        self.db.commit()

        logger.info(f"问答完成: answer length={len(answer)}, citations={len(valid_citation_map)}")

        return {
            "success": True,
            "agent_run_id": run_id,
            "question": question,
            "answer": answer,
            "evidence_pack": evidence_pack,
            "citation_map": valid_citation_map,
            "retrieved_chunks": len(items),
        }

    def _format_evidence(self, items: List[Dict[str, Any]]) -> str:
        """格式化证据为文本。"""
        evidence_parts = []

        for i, item in enumerate(items):
            evidence_id = item.get("evidence_id", f"E{i+1}")
            source_title = item.get("source_title", "未知来源")
            section_title = item.get("section_title", "")
            text = item.get("text", "")

            # 构建证据描述
            desc = f"[{evidence_id}] 来源：{source_title}"
            if section_title:
                desc += f"，章节：{section_title}"
            desc += f"\n{text}"

            evidence_parts.append(desc)

        return "\n\n".join(evidence_parts)

    def _extract_citations(
        self, answer: str, items: List[Dict[str, Any]]
    ) -> Dict[str, List[str]]:
        """
        从回答中提取引用。

        返回格式：{section_id: [evidence_id1, evidence_id2, ...]}
        """
        # 查找所有 [E1], [E2] 格式的引用
        citation_pattern = r'\[(E\d+)\]'
        found_citations = set(re.findall(citation_pattern, answer))

        # 构建 citation_map（使用 "answer" 作为 section_id）
        citation_map = {}
        if found_citations:
            citation_map["answer"] = list(found_citations)

        return citation_map
