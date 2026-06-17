"""
Report Composer 测试

测试汇报生成服务的三种模式：
1. 只有材料：生成材料阅读/调研汇报
2. 只有用户工作描述：生成工作周报
3. 材料 + 用户工作描述：融合生成完整汇报
"""

import pytest
from unittest.mock import MagicMock, patch
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace
from app.models import *
from app.services.report_composer_service import ReportComposerService
from app.tools.vector_store.in_memory_store import InMemoryVectorStore


def make_db():
    """创建测试数据库"""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id="default", name="默认工作区"))
    session.commit()
    return session


def test_report_from_material_only():
    """测试只有材料时生成材料汇报"""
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
                "is_reference": False,
                "contains_image_description": False,
            },
        },
    ]
    vector_store.upsert_chunks("knowledge_chunks", points)

    # Mock LLM
    mock_llm_obj = MagicMock()
    mock_llm_obj.chat.return_value = """# 项目进展汇报

## 一、主要风险

根据会议纪要，当前主要风险是数据标注进度滞后。[E1]

## 二、结论

需要密切关注数据标注进度。
"""

    with patch("app.services.knowledge_retrieval_service._get_embedding_client") as mock_embed, \
         patch("app.services.report_composer_service._get_llm_client", return_value=mock_llm_obj):

        mock_embed_obj = MagicMock()
        mock_embed_obj.embed.return_value = [0.1, 0.2, 0.3]
        mock_embed.return_value = mock_embed_obj

        service = ReportComposerService(db, vector_store)
        result = service.compose(
            workspace_id="default",
            title="项目进展汇报",
            report_type="material",
            source_ids=["source-1"],
        )

    assert result["success"] is True
    assert result["report_type"] == "material"
    assert result["document_saved"] is True
    assert "E1" in result["citation_map"].get("report", [])
    assert result["agent_run_id"] is not None
    assert result["document_id"] is not None

    db.close()


def test_report_from_work_notes_only():
    """测试只有工作描述时生成工作周报"""
    db = make_db()
    vector_store = InMemoryVectorStore()

    # Mock LLM
    mock_llm_obj = MagicMock()
    mock_llm_obj.chat.side_effect = [
        # 工作描述专业化
        "本周主要完成了以下工作：\n1. 完成数据标注任务 100 条\n2. 修复了 3 个 bug",
        # 生成周报
        """# 本周工作周报

## 一、工作内容

1. 完成数据标注任务 100 条
2. 修复了 3 个 bug

## 二、下周计划

继续推进数据标注工作。
""",
    ]

    with patch("app.services.report_composer_service._get_llm_client", return_value=mock_llm_obj):
        service = ReportComposerService(db, vector_store)
        result = service.compose(
            workspace_id="default",
            title="本周工作周报",
            report_type="work_notes",
            work_notes="这周做了数据标注，做了100条，还修了3个bug",
        )

    assert result["success"] is True
    assert result["report_type"] == "work_notes"
    assert result["document_saved"] is True
    assert result["work_summary"] != ""
    assert result["agent_run_id"] is not None

    db.close()


def test_report_from_material_and_work_notes():
    """测试材料 + 工作描述生成融合汇报"""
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
                "is_reference": False,
                "contains_image_description": False,
            },
        },
    ]
    vector_store.upsert_chunks("knowledge_chunks", points)

    # Mock LLM - structurer uses its own client, generate uses composer's
    mock_llm_obj = MagicMock()
    mock_llm_obj.chat.return_value = """# 项目进展汇报

## 一、本周工作

本周主要完成了数据标注任务，完成 100 条标注。

## 二、风险分析

根据会议纪要，当前主要风险是数据标注进度滞后。[E1]

## 三、结论

需要继续推进数据标注工作。
"""

    with patch("app.services.knowledge_retrieval_service._get_embedding_client") as mock_embed, \
         patch("app.services.report_composer_service._get_llm_client", return_value=mock_llm_obj), \
         patch("app.services.work_notes_structurer_service._get_llm_client", return_value=mock_llm_obj):

        mock_embed_obj = MagicMock()
        mock_embed_obj.embed.return_value = [0.1, 0.2, 0.3]
        mock_embed.return_value = mock_embed_obj

        service = ReportComposerService(db, vector_store)
        result = service.compose(
            workspace_id="default",
            title="项目进展汇报",
            report_type="fusion",
            source_ids=["source-1"],
            work_notes="这周做了数据标注，做了100条",
        )

    assert result["success"] is True
    assert result["report_type"] == "fusion"
    assert result["document_saved"] is True
    assert result["work_summary"] != ""
    assert "E1" in result["citation_map"].get("report", [])

    db.close()


def test_work_notes_professional_rewrite():
    """测试工作描述专业化改写"""
    db = make_db()
    vector_store = InMemoryVectorStore()

    # Mock LLM
    mock_llm_obj = MagicMock()
    mock_llm_obj.chat.side_effect = [
        # 工作描述专业化
        "本周主要完成了以下工作：\n1. 完成数据标注任务 100 条\n2. 修复了 3 个 bug",
        # 生成周报
        "# 本周工作周报\n\n## 工作内容\n\n1. 完成数据标注任务 100 条\n2. 修复了 3 个 bug",
    ]

    with patch("app.services.report_composer_service._get_llm_client", return_value=mock_llm_obj):
        service = ReportComposerService(db, vector_store)
        result = service.compose(
            workspace_id="default",
            title="本周工作周报",
            report_type="work_notes",
            work_notes="这周做了数据标注，做了100条，还修了3个bug",
        )

    assert result["success"] is True
    assert result["work_summary"] != ""
    assert "100" in result["work_summary"]  # 应该包含原始信息

    db.close()


def test_report_document_saved_for_all_modes():
    """测试所有模式都能保存文档"""
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 写入测试数据
    points = [
        {
            "point_id": "v1:0",
            "vector": [0.1, 0.2, 0.3],
            "text": "测试内容",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "chunk_id": "v1:0",
                "source_title": "测试文档",
                "section_title": "测试",
                "is_active": True,
                "is_reference": False,
                "contains_image_description": False,
            },
        },
    ]
    vector_store.upsert_chunks("knowledge_chunks", points)

    # 测试三种模式
    modes = [
        ("material", {"source_ids": ["source-1"]}),
        ("work_notes", {"work_notes": "这周做了测试工作"}),
        ("fusion", {"source_ids": ["source-1"], "work_notes": "这周做了测试工作"}),
    ]

    for mode_name, params in modes:
        # Mock LLM
        mock_llm_obj = MagicMock()
        if mode_name == "work_notes":
            mock_llm_obj.chat.side_effect = [
                "专业化的工作描述",
                "# 工作周报\n\n测试工作内容",
            ]
        elif mode_name == "fusion":
            mock_llm_obj.chat.side_effect = [
                "专业化的工作描述",
                "# 融合汇报\n\n材料内容 + 工作内容",
            ]
        else:
            mock_llm_obj.chat.return_value = "# 材料汇报\n\n材料内容"

        with patch("app.services.knowledge_retrieval_service._get_embedding_client") as mock_embed, \
             patch("app.services.report_composer_service._get_llm_client", return_value=mock_llm_obj):

            mock_embed_obj = MagicMock()
            mock_embed_obj.embed.return_value = [0.1, 0.2, 0.3]
            mock_embed.return_value = mock_embed_obj

            service = ReportComposerService(db, vector_store)
            result = service.compose(
                workspace_id="default",
                title=f"测试汇报 - {mode_name}",
                report_type=mode_name,
                **params,
            )

        assert result["success"] is True, f"{mode_name} 模式失败"
        assert result["document_saved"] is True, f"{mode_name} 模式文档未保存"
        assert result["document_id"] is not None, f"{mode_name} 模式无 document_id"

    db.close()


def test_work_notes_only_does_not_fail_without_evidence():
    """测试只有工作描述时不会因为没有 evidence 而失败"""
    db = make_db()
    vector_store = InMemoryVectorStore()

    # Mock LLM
    mock_llm_obj = MagicMock()
    mock_llm_obj.chat.side_effect = [
        "专业化的工作描述",
        "# 工作周报\n\n测试工作内容",
    ]

    with patch("app.services.report_composer_service._get_llm_client", return_value=mock_llm_obj):
        service = ReportComposerService(db, vector_store)
        result = service.compose(
            workspace_id="default",
            title="工作周报",
            report_type="work_notes",
            work_notes="这周做了测试工作",
        )

    assert result["success"] is True
    assert result["document_saved"] is True
    assert result["evidence_pack"] == {}  # 没有证据

    db.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
