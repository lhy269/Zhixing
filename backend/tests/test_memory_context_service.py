"""
Memory Context Service 测试

测试按任务类型加载 memory + update policy。
"""

import json
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace
from app.models.user_memory import UserMemory
from app.models.memory_event import MemoryEvent
from app.services.memory_context_service import MemoryContextService
from app.services.memory_update_policy import MemoryUpdatePolicy


@pytest.fixture
def mem_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id="default", name="默认工作区"))
    session.commit()

    # 写入写作风格 memory
    session.add(UserMemory(
        id="mem1", workspace_id="default", memory_type="writing_style",
        content=json.dumps({"tone": "正式技术汇报", "structure": "结论先行", "rules": ["简洁", "数据驱动"]}, ensure_ascii=False),
        confidence=0.8, status="active",
    ))
    # 写入项目 memory
    session.add(MemoryEvent(
        id="evt1", workspace_id="default", source_type="report",
        event_type="milestone", title="RAG pipeline 完成",
        content="完成了 hybrid+rerank pipeline，recall@10 提升 5pp", importance=0.9,
    ))
    session.add(MemoryEvent(
        id="evt2", workspace_id="default", source_type="conversation",
        event_type="risk", title="数据标注进度滞后",
        content="标注团队人力不足，需要协调资源", importance=0.7,
    ))
    session.commit()
    return session


@pytest.fixture
def ctx(mem_db):
    return MemoryContextService(mem_db)


class TestMemoryContext:
    def test_report_context_loads_writing_style(self, ctx):
        result = ctx.build_context("default", "report_generation")
        memories = result["user_memories"]
        assert len(memories) >= 1
        assert any(m["memory_type"] == "writing_style" for m in memories)

    def test_qa_context_loads_events(self, ctx):
        result = ctx.build_context("default", "paper_qa")
        assert len(result["project_events"]) > 0

    def test_task_planning_loads_risks(self, ctx):
        result = ctx.build_context("default", "task_planning")
        events = result["project_events"]
        assert any(e["event_type"] == "risk" for e in events)

    def test_context_text_format(self, ctx):
        result = ctx.build_context("default", "report_generation")
        text = result["context_text"]
        assert "正式技术汇报" in text or "RAG pipeline" in text

    def test_record_usage(self, ctx):
        ctx.record_usage("mem1")
        # 不抛异常即通过


class TestUpdatePolicy:
    def test_report_generated_triggers(self):
        assert MemoryUpdatePolicy.should_extract("report_generated") is True

    def test_task_plan_confirmed_triggers(self):
        assert MemoryUpdatePolicy.should_extract("task_plan_confirmed") is True

    def test_chat_skips(self):
        assert MemoryUpdatePolicy.should_extract("chat") is False

    def test_simple_crud_skips(self):
        assert MemoryUpdatePolicy.should_extract("simple_crud") is False

    def test_update_higher_confidence(self):
        assert MemoryUpdatePolicy.should_update_memory("writing_style", 0.5, 0.7) is True

    def test_no_update_lower_confidence(self):
        assert MemoryUpdatePolicy.should_update_memory("writing_style", 0.8, 0.6) is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
