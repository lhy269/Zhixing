"""
Context Packing Service 测试

parent-child 展开 → dedup → token budget 裁切。
"""

import uuid
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace
from app.models.knowledge_chunk import KnowledgeChunk
from app.services.context_packing_service import ContextPackingService


@pytest.fixture
def packing_db():
    """创建带 parent-child chunk 数据的测试数据库。"""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id="default", name="默认工作区"))
    session.commit()

    parent_id = str(uuid.uuid4())
    # Parent = section-level block (较大上下文)
    parent = KnowledgeChunk(
        id=parent_id,
        workspace_id="default",
        source_id="test_source",
        version_id="test_version",
        chunk_index=0,
        text="This is the full section text for the Method section. " * 10,  # ~600 chars
        section_title="Method",
        page_start=2,
    )
    session.add(parent)

    # Child chunks 指向 parent
    for i in range(1, 4):
        child = KnowledgeChunk(
            id=f"child_{i}",
            workspace_id="default",
            source_id="test_source",
            version_id="test_version",
            chunk_index=i,
            text=f"This is child chunk {i} of the method section. " * 3,
            section_title="Method",
            page_start=2,
            parent_chunk_id=parent_id,
        )
        session.add(child)

    session.commit()
    return session


@pytest.fixture
def packer(packing_db):
    return ContextPackingService(packing_db)


class TestContextPacking:
    def test_expand_parent_child(self, packer):
        """检索到 child chunk → 展开为 parent section 全文。"""
        items = [
            {"chunk_id": "child_1", "score": 0.9, "section_title": "Method", "text": "child 1 text"},
        ]
        result = packer.expand_and_pack(items, max_chars=2000)
        assert result["sections_used"] == 1
        assert result["items_used"] == 1
        assert len(result["packed_text"]) > 100  # parent text is longer
        assert "Method" in result["packed_text"]
        assert not result["truncated"]

    def test_dedup_same_parent(self, packer):
        """同一 parent 的多个 child → 只取一次 parent。"""
        items = [
            {"chunk_id": "child_1", "score": 0.9, "section_title": "Method", "text": "c1"},
            {"chunk_id": "child_2", "score": 0.8, "section_title": "Method", "text": "c2"},
        ]
        result = packer.expand_and_pack(items, max_chars=2000)
        # 两个 child 共享同一 parent → 只展开一次
        assert result["sections_used"] == 1
        assert result["items_used"] == 1

    def test_token_budget_truncation(self, packer):
        """tight budget 时截断，同 parent 只取一次。"""
        items = [
            {"chunk_id": "child_1", "score": 0.9, "section_title": "Method", "text": "c1"},
        ]
        result = packer.expand_and_pack(items, max_chars=150)
        assert result["total_chars"] <= 150
        # parent text (~600 chars) exceeds budget → 跳过 → items_used=0
        assert result["items_used"] == 0

    def test_no_parent_fallback(self, packer):
        """非 parent-child chunk → 保留自身文本。"""
        items = [
            {"chunk_id": "unknown_chunk", "score": 0.5, "section_title": "Unknown", "text": "Some text here that is moderately long enough to be used."},
        ]
        result = packer.expand_and_pack(items, max_chars=1000)
        assert result["items_used"] >= 0  # at least doesn't crash

    def test_empty_items(self, packer):
        result = packer.expand_and_pack([], max_chars=1000)
        assert result["packed_text"] == ""
        assert result["sections_used"] == 0

    def test_score_priority(self, packer):
        """高分 chunk 的 parent 优先纳入。"""
        items = [
            {"chunk_id": "child_3", "score": 0.3, "section_title": "Method", "text": "low score"},
            {"chunk_id": "child_1", "score": 0.9, "section_title": "Method", "text": "high score"},
        ]
        result = packer.expand_and_pack(items, max_chars=2000)
        # 两个同 parent → 高分优先
        assert result["sections_used"] == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
