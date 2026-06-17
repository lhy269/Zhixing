"""
Agentic RAG Workflow 测试

测试完整 workflow: plan → retrieve → verify → generate → citation check
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace
from app.agents.workflow import AgenticRAGWorkflow
from app.tools.vector_store.in_memory_store import InMemoryVectorStore


@pytest.fixture
def workflow_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id="default", name="默认工作区"))
    session.commit()
    return session


@pytest.fixture
def vector_store():
    return InMemoryVectorStore()


class TestWorkflowNodes:
    """各节点独立测试。"""

    def test_query_planner(self):
        from app.agents.nodes.query_planner import QueryPlannerNode
        node = QueryPlannerNode()
        result = node._run("run1", "default", {"question": "这篇论文的方法是什么？有什么贡献？"})
        assert len(result["queries"]) >= 2
        assert "plan_summary" in result

    def test_evidence_verifier_insufficient(self):
        from app.agents.nodes.evidence_verifier import EvidenceVerifierNode
        node = EvidenceVerifierNode()
        result = node._run("run1", "default", {"evidence_pack": {"items": []}})
        assert result["verdict"] == "insufficient"

    def test_evidence_verifier_sufficient(self):
        from app.agents.nodes.evidence_verifier import EvidenceVerifierNode
        node = EvidenceVerifierNode()
        items = [
            {"chunk_id": "c1", "score": 0.85, "text": "method details"},
            {"chunk_id": "c2", "score": 0.70, "text": "experiment results"},
        ]
        result = node._run("run1", "default", {"evidence_pack": {"items": items}})
        assert result["verdict"] == "sufficient"

    def test_citation_checker_all_valid(self):
        from app.agents.nodes.citation_checker import CitationCheckerNode
        node = CitationCheckerNode()
        answer = "根据证据 [E1] 和 [E2]，该方法的准确率为 98.93%。"
        evidence_pack = {
            "items": [
                {"evidence_id": "E1", "text": "accuracy 98.93"},
                {"evidence_id": "E2", "text": "method details"},
            ]
        }
        result = node._run("run1", "default", {"answer": answer, "evidence_pack": evidence_pack})
        assert result["all_citations_valid"] is True

    def test_citation_checker_invalid(self):
        from app.agents.nodes.citation_checker import CitationCheckerNode
        node = CitationCheckerNode()
        answer = "根据证据 [E1] 和 [E3]，该方法的准确率为 98.93%。"
        evidence_pack = {
            "items": [
                {"evidence_id": "E1", "text": "accuracy 98.93"},
            ]
        }
        result = node._run("run1", "default", {"answer": answer, "evidence_pack": evidence_pack})
        assert result["all_citations_valid"] is False
        assert "E3" in result["invalid_ids"]


class TestWorkflowWithIngestion:
    """完整 workflow 集成测试：ingest → retrieve → verify → generate → check。"""

    def test_full_workflow_no_answer_gate(self, workflow_db, vector_store):
        """证据不足时不生成答案。"""
        wf = AgenticRAGWorkflow(
            vector_store=vector_store,
            llm_client=None,  # 不调 LLM → 走 no-answer 路径
        )
        result = wf.run(
            question="这篇论文是否讨论了作者的求职计划？",
            workspace_id="default",
            db_session=workflow_db,
        )
        assert result["success"]
        # 无检索结果 → gate insufficient
        assert "steps" in result
        step_nodes = [s["node"] for s in result["steps"]]
        assert "query_planner" in step_nodes
        assert "evidence_retriever" in step_nodes
        assert "evidence_verifier" in step_nodes

    def test_workflow_steps_sequence(self, workflow_db, vector_store):
        """验证 workflow 产生正确顺序的 step 记录。"""
        # 先注入一些数据到向量库
        import uuid
        from app.models.knowledge_source import KnowledgeSource
        from app.models.knowledge_source_version import KnowledgeSourceVersion
        from app.models.knowledge_chunk import KnowledgeChunk

        sid = str(uuid.uuid4())
        vid = str(uuid.uuid4())

        workflow_db.add(KnowledgeSource(id=sid, workspace_id="default", type="paper", title="Test", origin="upload", status="indexed"))
        workflow_db.add(KnowledgeSourceVersion(id=vid, source_id=sid, content_hash="h", parser_name="test", embedding_model="test", is_active=True, index_status="indexed"))
        workflow_db.add(KnowledgeChunk(id="c1", workspace_id="default", source_id=sid, version_id=vid, chunk_index=0, text="test chunk content about fault diagnosis", section_title="Method"))
        workflow_db.commit()

        # 向量库插入
        vector_store.upsert_chunks("knowledge_chunks", [{
            "point_id": f"{vid}:0",
            "vector": [0.1] * 256,
            "payload": {
                "chunk_id": "c1", "source_id": sid, "version_id": vid,
                "workspace_id": "default", "source_title": "Test Paper",
                "section_title": "Method", "is_active": True,
                "is_reference": False, "contains_image_description": False,
            },
        }])

        wf = AgenticRAGWorkflow(vector_store=vector_store, llm_client=None)
        result = wf.run(
            question="What is the fault diagnosis method?",
            workspace_id="default",
            source_ids=[sid],
            db_session=workflow_db,
        )
        assert result["success"]
        steps = result["steps"]
        assert len(steps) >= 3  # plan + retrieve + verify (no LLM → no generate step)

        # Check AgentRun created
        from app.repositories.agent_run_repo import AgentRunRepository
        repo = AgentRunRepository(workflow_db)
        run = repo.get_by_id(result["agent_run_id"])
        assert run is not None
        assert run.stage == "qa"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
