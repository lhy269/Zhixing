"""
Paper QA Skill

基于 AgenticRAGWorkflow 的单篇/多文档问答 Skill。
"""

from typing import Dict, Any, List, Optional
from .base import BaseSkill, SkillResult


class PaperQASkill(BaseSkill):
    """论文/文档问答 Skill。"""

    name = "paper_qa"
    description = "基于 RAG 的单篇或多文档问答，支持 evidence gate 和 citation check"
    input_schema = {
        "question": "string (required)",
        "source_ids": "list[string] (optional)",
        "top_k": "int (default 10)",
    }
    required_tools = ["knowledge_retrieval", "hybrid_retriever", "reranker"]
    uses_memory = ["project_context"]
    eval_cases = ["qa_basic", "qa_no_answer"]

    def execute(self, workspace_id: str, **kwargs) -> SkillResult:
        question = kwargs.get("question", "")
        if not question:
            return SkillResult(False, error="question is required")

        source_ids = kwargs.get("source_ids")
        top_k = kwargs.get("top_k", 10)
        use_hierarchical = kwargs.get("use_hierarchical", False)

        from ..db.session import SessionLocal
        from ..core.vector_store_factory import get_vector_store
        from ..agents.workflow import AgenticRAGWorkflow

        db = SessionLocal()
        try:
            vector_store = get_vector_store()
            wf = AgenticRAGWorkflow(vector_store=vector_store, db_session_factory=SessionLocal)
            result = wf.run(
                question=question,
                workspace_id=workspace_id,
                source_ids=source_ids,
                top_k=top_k,
                use_hierarchical=use_hierarchical,
                db_session=db,
            )
            return SkillResult(
                success=result.get("success", False),
                data={
                    "answer": result.get("answer", ""),
                    "evidence_pack": result.get("evidence_pack", {}),
                    "citation_map": result.get("citation_map", {}),
                    "agent_run_id": result.get("agent_run_id"),
                    "steps": result.get("steps", []),
                },
            )
        except Exception as e:
            return SkillResult(False, error=str(e))
        finally:
            db.close()
