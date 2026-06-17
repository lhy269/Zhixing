"""
Wiki Extraction 测试

测试 Wiki 提取和检索服务。
"""

import pytest
from unittest.mock import MagicMock, patch
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace
from app.models.wiki_page import WikiPage
from app.models.wiki_item import WikiItem
from app.services.wiki_extraction_service import WikiExtractionService
from app.services.wiki_retrieval_service import WikiRetrievalService
from app.tools.vector_store.in_memory_store import InMemoryVectorStore


def make_db():
    """创建测试数据库"""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id="default", name="默认工作区"))
    session.commit()
    return session


def test_wiki_extraction_service_extract_and_update():
    """测试 Wiki 提取服务（规则抽取）"""
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 写入测试数据（包含能被规则模式匹配的文本）
    points = [
        {
            "point_id": "v1:0",
            "vector": [0.1, 0.2, 0.3],
            "text": "风险：数据标注进度比计划延迟两天，存在质量风险。问题：模型训练时间可能超出预期。",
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

    # Mock embedding_client（规则抽取不需要 LLM）
    mock_embed_obj = MagicMock()
    mock_embed_obj.embed.return_value = [0.1, 0.2, 0.3]

    with patch("app.services.knowledge_retrieval_service._get_embedding_client", return_value=mock_embed_obj):

        service = WikiExtractionService(db, vector_store)
        result = service.extract_and_update(
            workspace_id="default",
            page_type="risk_register",
            page_title="风险台账",
            top_k=5,
            use_llm=False,  # 使用规则抽取
        )

    # 规则抽取应该能匹配到 "风险：xxx" 模式
    assert result.get("page") is not None
    assert len(result.get("items", [])) > 0
    print(f"规则抽取成功: {len(result.get('items', []))} 个 Wiki 项")


def test_wiki_retrieval_service_search():
    """测试 Wiki 检索服务"""
    db = make_db()

    # 手动创建 Wiki 页面和条目
    page = WikiPage(
        id="page-1",
        workspace_id="default",
        page_type="risk_register",
        title="风险台账",
        status="active",
    )
    db.add(page)

    item = WikiItem(
        id="item-1",
        page_id="page-1",
        workspace_id="default",
        item_type="risk",
        title="数据标注延期",
        content_json={"content": "数据标注进度比计划延迟两天"},
        source_ids_json=["source-1"],
        chunk_ids_json=["v1:0"],
        status="active",
    )
    db.add(item)
    db.commit()

    service = WikiRetrievalService(db)

    # 搜索所有页面
    result = service.search(workspace_id="default")
    assert len(result["pages"]) == 1
    assert len(result["items"]) == 1

    # 按类型过滤
    result = service.search(workspace_id="default", page_type="risk_register")
    assert len(result["pages"]) == 1

    # 按关键词搜索
    result = service.search(workspace_id="default", query="数据标注")
    assert len(result["items"]) == 1

    db.close()


def test_wiki_retrieval_service_get_page_detail():
    """测试获取 Wiki 页面详情"""
    db = make_db()

    # 手动创建 Wiki 页面和条目
    page = WikiPage(
        id="page-1",
        workspace_id="default",
        page_type="risk_register",
        title="风险台账",
        status="active",
    )
    db.add(page)

    item = WikiItem(
        id="item-1",
        page_id="page-1",
        workspace_id="default",
        item_type="risk",
        title="数据标注延期",
        content_json={"content": "数据标注进度比计划延迟两天"},
        status="active",
    )
    db.add(item)
    db.commit()

    service = WikiRetrievalService(db)

    page_detail = service.get_page_detail("page-1")

    assert page_detail is not None
    assert page_detail["id"] == "page-1"
    assert page_detail["page_type"] == "risk_register"
    assert len(page_detail["items"]) == 1
    assert page_detail["items"][0]["title"] == "数据标注延期"

    db.close()


def test_wiki_retrieval_service_find_items_by_chunk_id():
    """测试查找引用了指定 chunk 的条目"""
    db = make_db()

    # 手动创建 Wiki 页面和条目
    page = WikiPage(
        id="page-1",
        workspace_id="default",
        page_type="risk_register",
        title="风险台账",
        status="active",
    )
    db.add(page)

    item = WikiItem(
        id="item-1",
        page_id="page-1",
        workspace_id="default",
        item_type="risk",
        title="数据标注延期",
        content_json={"content": "数据标注进度比计划延迟两天"},
        chunk_ids_json=["v1:0", "v1:1"],
        status="active",
    )
    db.add(item)
    db.commit()

    service = WikiRetrievalService(db)

    items = service.find_items_by_chunk_id("default", "v1:0")

    assert len(items) == 1
    assert items[0]["id"] == "item-1"

    db.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
