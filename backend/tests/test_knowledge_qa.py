"""
Knowledge QA 测试

测试知识问答服务的各个环节。
"""

import pytest
from unittest.mock import MagicMock, patch
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace
from app.services.knowledge_retrieval_service import KnowledgeRetrievalService
from app.services.knowledge_qa_service import KnowledgeQAService
from app.tools.vector_store.in_memory_store import InMemoryVectorStore


def make_db():
    """创建测试数据库"""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id="default", name="默认工作区"))
    session.commit()
    return session


def test_retrieval_service_retrieves_chunks():
    """测试检索服务检索 chunks"""
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 先写入一些测试数据
    points = [
        {
            "point_id": "v1:0",
            "vector": [0.1, 0.2, 0.3],
            "text": "数据标注进度比计划延迟两天。",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "chunk_id": "v1:0",
                "source_title": "项目会议纪要",
                "section_title": "风险",
                "is_active": True,
                "is_reference": False,
                "contains_image_description": False,
                "is_reference": False,
                "contains_image_description": False,
            },
        },
        {
            "point_id": "v1:1",
            "vector": [0.4, 0.5, 0.6],
            "text": "模型训练计划分为三个阶段。",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "chunk_id": "v1:1",
                "source_title": "项目会议纪要",
                "section_title": "计划",
                "is_active": True,
                "is_reference": False,
                "contains_image_description": False,
                "is_reference": False,
                "contains_image_description": False,
            },
        },
    ]

    vector_store.upsert_chunks("knowledge_chunks", points)

    # Mock embedding_client
    mock_embed_obj = MagicMock()
    mock_embed_obj.embed.return_value = [0.1, 0.2, 0.3]

    with patch("app.services.knowledge_retrieval_service._get_embedding_client", return_value=mock_embed_obj):

        service = KnowledgeRetrievalService(vector_store, db)
        result = service.retrieve(
            query="项目风险",
            workspace_id="default",
            top_k=5,
        )

    assert "items" in result
    assert len(result["items"]) > 0
    assert result["query"] == "项目风险"


def test_retrieval_service_filters_by_source_ids():
    """测试检索服务按 source_ids 过滤"""
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 写入两个不同 source 的数据
    points = [
        {
            "point_id": "v1:0",
            "vector": [0.1, 0.2, 0.3],
            "text": "来源 1 的内容",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "chunk_id": "v1:0",
                "source_title": "来源 1",
                "is_active": True,
                "is_reference": False,
                "contains_image_description": False,
            },
        },
        {
            "point_id": "v2:0",
            "vector": [0.4, 0.5, 0.6],
            "text": "来源 2 的内容",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-2",
                "version_id": "v2",
                "chunk_id": "v2:0",
                "source_title": "来源 2",
                "is_active": True,
                "is_reference": False,
                "contains_image_description": False,
            },
        },
    ]

    vector_store.upsert_chunks("knowledge_chunks", points)

    # Mock embedding_client
    mock_embed_obj = MagicMock()
    mock_embed_obj.embed.return_value = [0.1, 0.2, 0.3]

    with patch("app.services.knowledge_retrieval_service._get_embedding_client", return_value=mock_embed_obj):

        service = KnowledgeRetrievalService(vector_store, db)

        # 只检索 source-1
        result = service.retrieve(
            query="测试",
            workspace_id="default",
            source_ids=["source-1"],
            top_k=5,
        )

    # 验证只返回 source-1 的结果
    items = result.get("items", [])
    for item in items:
        assert item.get("source_id") == "source-1"


def test_qa_service_returns_answer_with_citation():
    """测试 QA 服务返回带引用的回答"""
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 写入测试数据
    points = [
        {
            "point_id": "v1:0",
            "vector": [0.1, 0.2, 0.3],
            "text": "数据标注进度比计划延迟两天。",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "chunk_id": "v1:0",
                "source_title": "项目会议纪要",
                "section_title": "风险",
                "is_active": True,
                "is_reference": False,
                "contains_image_description": False,
            },
        },
    ]

    vector_store.upsert_chunks("knowledge_chunks", points)

    # Mock embedding_client 和 llm_client
    mock_embed_obj = MagicMock()
    mock_embed_obj.embed.return_value = [0.1, 0.2, 0.3]

    mock_llm_obj = MagicMock()
    mock_llm_obj.chat.return_value = "根据会议纪要，当前主要风险是数据标注进度滞后。[E1]"

    with patch("app.services.knowledge_retrieval_service._get_embedding_client", return_value=mock_embed_obj), \
         patch("app.services.knowledge_qa_service._get_llm_client", return_value=mock_llm_obj):

        service = KnowledgeQAService(db, vector_store)
        result = service.ask(
            workspace_id="default",
            question="当前主要风险是什么？",
            top_k=5,
        )

    assert result["success"] is True
    assert "answer" in result
    assert "evidence_pack" in result
    assert "citation_map" in result


def test_qa_service_returns_insufficient_evidence():
    """测试 QA 服务在无证据时返回提示"""
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 不写入任何数据

    # Mock embedding_client
    mock_embed_obj = MagicMock()
    mock_embed_obj.embed.return_value = [0.1, 0.2, 0.3]

    with patch("app.services.knowledge_retrieval_service._get_embedding_client", return_value=mock_embed_obj):

        service = KnowledgeQAService(db, vector_store)
        result = service.ask(
            workspace_id="default",
            question="测试问题",
            top_k=5,
        )

    assert result["success"] is True
    assert "无法回答" in result["answer"]
    assert result["retrieved_chunks"] == 0


def test_qa_service_extracts_citations():
    """测试 QA 服务提取引用"""
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 写入测试数据
    points = [
        {
            "point_id": "v1:0",
            "vector": [0.1, 0.2, 0.3],
            "text": "证据 1",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "chunk_id": "v1:0",
                "source_title": "来源 1",
                "is_active": True,
                "is_reference": False,
                "contains_image_description": False,
            },
        },
        {
            "point_id": "v1:1",
            "vector": [0.4, 0.5, 0.6],
            "text": "证据 2",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "chunk_id": "v1:1",
                "source_title": "来源 1",
                "is_active": True,
                "is_reference": False,
                "contains_image_description": False,
            },
        },
    ]

    vector_store.upsert_chunks("knowledge_chunks", points)

    # Mock embedding_client 和 llm_client
    mock_embed_obj = MagicMock()
    mock_embed_obj.embed.return_value = [0.1, 0.2, 0.3]

    mock_llm_obj = MagicMock()
    mock_llm_obj.chat.return_value = "根据证据，结论是 [E1] 和 [E2]。"

    with patch("app.services.knowledge_retrieval_service._get_embedding_client", return_value=mock_embed_obj), \
         patch("app.services.knowledge_qa_service._get_llm_client", return_value=mock_llm_obj):

        service = KnowledgeQAService(db, vector_store)
        result = service.ask(
            workspace_id="default",
            question="测试问题",
            top_k=5,
        )

    assert result["success"] is True
    citation_map = result.get("citation_map", {})
    assert len(citation_map) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
