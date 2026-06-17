"""
Replay 测试

测试回放服务。
"""

import pytest
import uuid
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace
from app.models.agent_run import AgentRun
from app.models.agent_step import AgentStep
from app.models.retrieval_trace import RetrievalTrace
from app.services.replay_service import ReplayService


def make_db():
    """创建测试数据库"""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id="default", name="默认工作区"))
    session.commit()
    return session


def make_agent_run(db, status="completed"):
    """创建测试用 AgentRun"""
    run = AgentRun(
        id=str(uuid.uuid4()),
        workspace_id="default",
        stage="qa",
        intent="knowledge_qa",
        input_message="测试问题",
        output_response="测试回答",
        status=status,
        started_at=datetime.utcnow(),
        ended_at=datetime.utcnow(),
    )
    db.add(run)
    db.commit()
    return run


def test_replay_service_get_run_trace():
    """测试获取运行轨迹"""
    db = make_db()
    run = make_agent_run(db)

    # 创建步骤
    step = AgentStep(
        id=str(uuid.uuid4()),
        agent_run_id=run.id,
        workspace_id="default",
        step_type="retrieval",
        step_order=1,
        node_name="retrieve_evidence",
        status="completed",
    )
    db.add(step)

    # 创建检索追踪
    trace = RetrievalTrace(
        id=str(uuid.uuid4()),
        agent_run_id=run.id,
        workspace_id="default",
        query="测试问题",
        top_k=10,
        results_count=5,
    )
    db.add(trace)
    db.commit()

    service = ReplayService(db)
    result = service.get_run_trace(run.id)

    assert result["run"] is not None
    assert result["run"]["id"] == run.id
    assert len(result["steps"]) == 1
    assert len(result["retrieval_traces"]) == 1
    assert len(result["timeline"]) > 0

    db.close()


def test_replay_service_get_run_trace_not_found():
    """测试获取不存在的运行轨迹"""
    db = make_db()

    service = ReplayService(db)
    result = service.get_run_trace("non-existent-id")

    assert result["run"] is None
    assert result.get("error") is not None

    db.close()


def test_replay_service_compare_runs():
    """测试对比两次运行"""
    db = make_db()

    # 创建两次运行
    run_1 = make_agent_run(db, status="completed")
    run_2 = make_agent_run(db, status="failed")

    # 给第一次运行添加步骤
    step = AgentStep(
        id=str(uuid.uuid4()),
        agent_run_id=run_1.id,
        workspace_id="default",
        step_type="retrieval",
        step_order=1,
        status="completed",
    )
    db.add(step)
    db.commit()

    service = ReplayService(db)
    result = service.compare_runs(run_1.id, run_2.id)

    assert result["run_1"] is not None
    assert result["run_2"] is not None
    assert "diff" in result
    assert result["diff"]["status"]["changed"] is True
    assert result["diff"]["steps_count"]["changed"] is True

    db.close()


def test_replay_service_build_timeline():
    """测试构建时间线"""
    db = make_db()
    run = make_agent_run(db)

    # 创建步骤
    step = AgentStep(
        id=str(uuid.uuid4()),
        agent_run_id=run.id,
        workspace_id="default",
        step_type="retrieval",
        step_order=1,
        status="completed",
        created_at=datetime.utcnow(),
    )
    db.add(step)
    db.commit()

    service = ReplayService(db)
    result = service.get_run_trace(run.id)

    timeline = result["timeline"]

    # 验证时间线包含开始和结束事件
    event_types = [event["type"] for event in timeline]
    assert "run_start" in event_types
    assert "run_end" in event_types
    assert "step" in event_types

    db.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
