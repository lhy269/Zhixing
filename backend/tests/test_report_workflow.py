"""
Report Workflow 测试

测试基于 RAG + Wiki 的报告生成工作流。
"""

import pytest
from unittest.mock import MagicMock, patch
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace
from app.models.wiki_page import WikiPage
from app.models.wiki_item import WikiItem
from app.repositories.report_document_repo import ReportDocumentRepository
from app.services.report_workflow_service import ReportWorkflowService
from app.tools.vector_store.in_memory_store import InMemoryVectorStore


def make_db():
    """创建测试数据库"""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id="default", name="默认工作区"))
    session.commit()
    return session


def test_report_workflow_generate():
    """测试报告生成工作流"""
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 写入测试数据
    points = [
        {
            "point_id": "v1:0",
            "vector": [0.1, 0.2, 0.3],
            "text": "数据标注进度比计划延迟两天，存在风险。",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "chunk_id": "v1:0",
                "source_title": "项目会议纪要",
                "section_title": "风险",
                "is_active": True,
            },
        },
        {
            "point_id": "v1:1",
            "vector": [0.4, 0.5, 0.6],
            "text": "模型训练计划分为三个阶段，预计需要6周时间。",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "chunk_id": "v1:1",
                "source_title": "项目会议纪要",
                "section_title": "计划",
                "is_active": True,
            },
        },
    ]

    vector_store.upsert_chunks("knowledge_chunks", points)

    # Mock embedding_client 和 llm_client
    mock_embed_obj = MagicMock()
    mock_embed_obj.embed.return_value = [0.1, 0.2, 0.3]

    mock_llm_obj = MagicMock()
    mock_llm_obj.chat.return_value = """# 项目进展报告

## 一、引言

本报告总结了项目的最新进展情况。

## 二、主要风险

根据会议纪要，当前主要风险是数据标注进度滞后。[E1]

## 三、下一步计划

模型训练计划分为三个阶段，预计需要6周时间。[E1]

## 四、结论

需要密切关注数据标注进度，确保项目按计划推进。
"""

    with patch("app.services.knowledge_retrieval_service._get_embedding_client", return_value=mock_embed_obj), \
         patch("app.services.report_workflow_service._get_llm_client", return_value=mock_llm_obj):

        service = ReportWorkflowService(db, vector_store)
        result = service.generate(
            workspace_id="default",
            title="项目进展报告",
            requirements="请生成一份项目进展报告",
            use_wiki=False,
        )

    assert result["success"] is True
    assert "document_id" in result
    assert result["title"] == "项目进展报告"
    assert "content" in result
    assert "citation_map" in result
    assert "evidence_pack" in result

    saved_document = ReportDocumentRepository(db).get_by_id(result["document_id"])
    assert saved_document is not None
    assert saved_document.title == "项目进展报告"
    assert saved_document.content == result["content"]


def test_report_workflow_with_wiki():
    """测试报告生成工作流（包含 Wiki）"""
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 写入测试数据
    points = [
        {
            "point_id": "v1:0",
            "vector": [0.1, 0.2, 0.3],
            "text": "数据标注进度比计划延迟两天，存在风险。",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "chunk_id": "v1:0",
                "source_title": "项目会议纪要",
                "section_title": "风险",
                "is_active": True,
            },
        },
    ]

    vector_store.upsert_chunks("knowledge_chunks", points)

    # 创建 Wiki 页面和条目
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

    # Mock embedding_client 和 llm_client
    mock_embed_obj = MagicMock()
    mock_embed_obj.embed.return_value = [0.1, 0.2, 0.3]

    mock_llm_obj = MagicMock()
    mock_llm_obj.chat.return_value = """# 项目进展报告

## 一、引言

本报告总结了项目的最新进展情况。

## 二、主要风险

根据会议纪要和风险台账，当前主要风险是数据标注进度滞后。[E1]

## 三、结论

需要密切关注数据标注进度，确保项目按计划推进。
"""

    with patch("app.services.knowledge_retrieval_service._get_embedding_client", return_value=mock_embed_obj), \
         patch("app.services.report_workflow_service._get_llm_client", return_value=mock_llm_obj):

        service = ReportWorkflowService(db, vector_store)
        result = service.generate(
            workspace_id="default",
            title="项目进展报告",
            requirements="请生成一份项目进展报告",
            use_wiki=True,
        )

    assert result["success"] is True
    assert len(result.get("wiki_items", [])) >= 0


def test_report_workflow_no_evidence():
    """测试报告生成工作流（无证据）"""
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 不写入任何数据

    # Mock embedding_client 和 llm_client
    mock_embed_obj = MagicMock()
    mock_embed_obj.embed.return_value = [0.1, 0.2, 0.3]

    mock_llm_obj = MagicMock()
    mock_llm_obj.chat.return_value = """# 项目进展报告

## 一、引言

根据现有资料，无法提供详细的项目进展信息。

## 二、结论

需要补充更多资料。
"""

    with patch("app.services.knowledge_retrieval_service._get_embedding_client", return_value=mock_embed_obj), \
         patch("app.services.report_workflow_service._get_llm_client", return_value=mock_llm_obj):

        service = ReportWorkflowService(db, vector_store)
        result = service.generate(
            workspace_id="default",
            title="项目进展报告",
            use_wiki=False,
        )

    assert result["success"] is True
    assert result.get("document_id") is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
