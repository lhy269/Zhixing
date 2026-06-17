"""
Agent Trace 测试

测试 AgentStep 和 RetrievalTrace 模型及 Repository。
"""

import pytest
import uuid
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace
from app.models.agent_run import AgentRun
from app.models.agent_step import AgentStep
from app.models.retrieval_trace import RetrievalTrace
from app.repositories.agent_trace_repo import AgentStepRepository, RetrievalTraceRepository


def make_db():
    """创建测试数据库"""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id="default", name="默认工作区"))
    session.commit()
    return session


def make_agent_run(db):
    """创建测试用 AgentRun"""
    run = AgentRun(
        id=str(uuid.uuid4()),
        workspace_id="default",
        stage="qa",
        intent="knowledge_qa",
        input_message="测试问题",
        status="completed",
    )
    db.add(run)
    db.commit()
    return run


def test_agent_step_create():
    """测试创建 AgentStep"""
    db = make_db()
    run = make_agent_run(db)
    repo = AgentStepRepository(db)

    step = repo.create({
        "id": str(uuid.uuid4()),
        "agent_run_id": run.id,
        "workspace_id": "default",
        "step_type": "retrieval",
        "step_order": 1,
        "node_name": "retrieve_evidence",
        "input_json": {"query": "测试问题"},
        "status": "pending",
    })

    assert step.id is not None
    assert step.agent_run_id == run.id
    assert step.step_type == "retrieval"
    assert step.step_order == 1
    assert step.status == "pending"

    db.close()


def test_agent_step_get_by_agent_run():
    """测试获取 AgentRun 的所有步骤"""
    db = make_db()
    run = make_agent_run(db)
    repo = AgentStepRepository(db)

    # 创建多个步骤
    for i in range(3):
        repo.create({
            "id": str(uuid.uuid4()),
            "agent_run_id": run.id,
            "workspace_id": "default",
            "step_type": "retrieval",
            "step_order": i + 1,
            "status": "completed",
        })

    steps = repo.get_by_agent_run(run.id)

    assert len(steps) == 3
    # 验证按 step_order 排序
    assert steps[0].step_order == 1
    assert steps[1].step_order == 2
    assert steps[2].step_order == 3

    db.close()


def test_agent_step_update_status():
    """测试更新步骤状态"""
    db = make_db()
    run = make_agent_run(db)
    repo = AgentStepRepository(db)

    step = repo.create({
        "id": str(uuid.uuid4()),
        "agent_run_id": run.id,
        "workspace_id": "default",
        "step_type": "retrieval",
        "step_order": 1,
        "status": "pending",
    })

    updated = repo.update_status(
        step_id=step.id,
        status="completed",
        output_json={"results": 5},
        latency_ms=100,
    )

    assert updated.status == "completed"
    assert updated.output_json == {"results": 5}
    assert updated.latency_ms == 100

    db.close()


def test_retrieval_trace_create():
    """测试创建 RetrievalTrace"""
    db = make_db()
    run = make_agent_run(db)
    repo = RetrievalTraceRepository(db)

    trace = repo.create({
        "id": str(uuid.uuid4()),
        "agent_run_id": run.id,
        "workspace_id": "default",
        "query": "项目风险",
        "filters_json": {"workspace_id": "default", "is_active": True},
        "top_k": 10,
        "collection_name": "knowledge_chunks",
        "results_count": 5,
        "evidence_pack_json": {"items": [{"evidence_id": "E1"}]},
        "latency_ms": 50,
    })

    assert trace.id is not None
    assert trace.agent_run_id == run.id
    assert trace.query == "项目风险"
    assert trace.results_count == 5

    db.close()


def test_retrieval_trace_get_by_agent_run():
    """测试获取 AgentRun 的所有检索追踪"""
    db = make_db()
    run = make_agent_run(db)
    repo = RetrievalTraceRepository(db)

    # 创建多个追踪
    for i in range(2):
        repo.create({
            "id": str(uuid.uuid4()),
            "agent_run_id": run.id,
            "workspace_id": "default",
            "query": f"查询 {i+1}",
            "top_k": 10,
            "results_count": 5,
        })

    traces = repo.get_by_agent_run(run.id)

    assert len(traces) == 2

    db.close()


def test_retrieval_trace_get_by_workspace():
    """测试获取工作区的检索追踪"""
    db = make_db()
    run = make_agent_run(db)
    repo = RetrievalTraceRepository(db)

    # 创建追踪
    repo.create({
        "id": str(uuid.uuid4()),
        "agent_run_id": run.id,
        "workspace_id": "default",
        "query": "测试查询",
        "top_k": 10,
        "results_count": 5,
    })

    traces = repo.get_by_workspace("default", limit=10)

    assert len(traces) >= 1

    db.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
