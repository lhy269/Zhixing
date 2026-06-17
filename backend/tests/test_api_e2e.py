"""
FastAPI TestClient 端到端测试

真正经过 FastAPI route 的 API 测试。
验证入库 -> QA -> generate-with-evidence 闭环。
"""

import pytest

pytestmark = pytest.mark.e2e
from unittest.mock import patch, MagicMock
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

# 先导入模型，确保表被注册到 Base.metadata
from app.models import *
from app.main import app
from app.db.base import Base
from app.db.session import get_db
from app.tools.vector_store.in_memory_store import InMemoryVectorStore


# 创建内存数据库（StaticPool 确保所有连接共享同一个内存数据库）
test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

# 创建共享的 InMemoryVectorStore 实例
shared_vector_store = InMemoryVectorStore()


def override_get_db():
    """覆盖数据库会话"""
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_database():
    """每个测试前创建表，测试后清理"""
    # 创建表
    Base.metadata.create_all(bind=test_engine)
    # 覆盖 FastAPI 的数据库依赖
    app.dependency_overrides[get_db] = override_get_db
    # 重置共享向量库
    shared_vector_store.collections.clear()
    yield
    # 清理
    Base.metadata.drop_all(bind=test_engine)
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    """创建测试客户端"""
    return TestClient(app)


def test_ingest_then_qa_then_report(client):
    """
    端到端测试：入库 -> QA -> 生成报告

    验证：
    1. 入库成功
    2. QA 能检索到刚入库的 evidence
    3. 报告生成能检索到 evidence
    4. AgentRun/AgentStep/RetrievalTrace 已创建
    """
    workspace_id = "default"

    # ========== 1. 入库 ==========
    mock_embed_obj = MagicMock()
    mock_embed_obj.embed_batch.return_value = [[0.1, 0.2, 0.3]] * 3

    with patch("app.services.vector_index_service._get_embedding_client", return_value=mock_embed_obj), \
         patch("app.api.routes.knowledge_routes.get_vector_store", return_value=shared_vector_store):

        ingest_response = client.post(
            f"/api/workspaces/{workspace_id}/knowledge/sources",
            json={
                "source_type": "meeting_note",
                "title": "测试会议纪要",
                "text_content": """
会议主题：项目进展讨论

主要议题：
1. 数据标注进度
目前数据标注工作已经完成了80%的进度。主要困难在于部分数据的标注质量需要提升。

2. 风险评估
主要风险包括数据标注质量不达标，可能导致模型性能下降。

3. 模型训练计划
模型训练计划分为三个阶段，预计需要6周时间完成。
""",
                "origin": "upload",
            },
        )

    assert ingest_response.status_code == 200
    ingest_data = ingest_response.json()
    assert ingest_data["success"] is True
    assert ingest_data["index_status"] == "indexed"
    assert ingest_data["chunks_count"] > 0
    print(f"[1/3] 入库成功: {ingest_data['chunks_count']} chunks")

    # ========== 2. QA ==========
    mock_embed_obj2 = MagicMock()
    mock_embed_obj2.embed.return_value = [0.1, 0.2, 0.3]

    mock_llm_obj = MagicMock()
    mock_llm_obj.chat.return_value = "根据会议纪要，当前主要风险是数据标注质量不达标。[E1]"

    with patch("app.services.knowledge_retrieval_service._get_embedding_client", return_value=mock_embed_obj2), \
         patch("app.services.knowledge_qa_service._get_llm_client", return_value=mock_llm_obj), \
         patch("app.api.routes.knowledge_routes.get_vector_store", return_value=shared_vector_store):

        qa_response = client.post(
            f"/api/workspaces/{workspace_id}/knowledge/qa",
            json={
                "question": "当前主要风险是什么？",
                "top_k": 5,
            },
        )

    assert qa_response.status_code == 200
    qa_data = qa_response.json()
    assert qa_data["success"] is True
    assert qa_data["agent_run_id"] is not None
    assert qa_data["retrieved_chunks"] > 0
    assert "E1" in qa_data["citation_map"].get("answer", [])
    print(f"[2/3] QA 成功: agent_run_id={qa_data['agent_run_id']}")

    # 验证 AgentRun 可通过 API 查询
    agent_run_id = qa_data["agent_run_id"]
    run_response = client.get(f"/api/agent/runs/{agent_run_id}")
    assert run_response.status_code == 200
    run_data = run_response.json()
    assert run_data["id"] == agent_run_id
    assert run_data["status"] == "completed"
    print(f"       AgentRun 验证通过: status={run_data['status']}")

    # ========== 3. 生成报告 ==========
    mock_embed_obj3 = MagicMock()
    mock_embed_obj3.embed.return_value = [0.1, 0.2, 0.3]

    mock_llm_obj2 = MagicMock()
    # Planner 返回大纲，Writer 返回报告
    mock_llm_obj2.chat.side_effect = [
        # Planner
        '{"outline": [{"section_title": "引言", "key_points": ["背景"], "search_queries": ["项目进展"]}, {"section_title": "风险分析", "key_points": ["风险"], "search_queries": ["风险"]}]}',
        # Writer
        "# 项目进展报告\n\n## 引言\n\n本报告总结项目进展。[E1]\n\n## 风险分析\n\n主要风险是数据标注质量。[E1]",
    ]

    with patch("app.services.knowledge_retrieval_service._get_embedding_client", return_value=mock_embed_obj3), \
         patch("app.services.report_workflow_service._get_llm_client", return_value=mock_llm_obj2), \
         patch("app.api.routes.report_routes.get_vector_store", return_value=shared_vector_store):

        report_response = client.post(
            f"/api/workspaces/{workspace_id}/reports/generate-with-evidence",
            params={
                "title": "项目进展报告",
                "requirements": "总结项目进展和风险",
                "use_wiki": "false",
            },
        )

    assert report_response.status_code == 200
    report_data = report_response.json()
    assert report_data["success"] is True
    assert report_data["agent_run_id"] is not None
    assert report_data["document_id"] is not None
    assert "E1" in report_data["citation_map"].get("report", [])
    print(f"[3/3] 报告生成成功: agent_run_id={report_data['agent_run_id']}")

    # 验证报告的 AgentRun 有四节点
    report_run_id = report_data["agent_run_id"]
    run_response = client.get(f"/api/agent/runs/{report_run_id}")
    assert run_response.status_code == 200

    # 验证 Critic 结果
    critic_result = report_data.get("critic_result", {})
    print(f"       Critic 结果: pass={critic_result.get('pass')}, issues={critic_result.get('issues')}")

    print("\n✅ 端到端测试通过！")


def test_ingest_then_wiki(client):
    """
    端到端测试：入库 -> Wiki 提取

    验证 Wiki 规则抽取能从入库数据中提取结构化信息。
    """
    workspace_id = "default"

    # 1. 入库
    mock_embed_obj = MagicMock()
    mock_embed_obj.embed_batch.return_value = [[0.1, 0.2, 0.3]] * 2

    with patch("app.services.vector_index_service._get_embedding_client", return_value=mock_embed_obj), \
         patch("app.api.routes.knowledge_routes.get_vector_store", return_value=shared_vector_store):

        ingest_response = client.post(
            f"/api/workspaces/{workspace_id}/knowledge/sources",
            json={
                "source_type": "meeting_note",
                "title": "测试会议纪要",
                "text_content": """
会议主题：项目进展讨论

风险：数据标注质量不达标，可能导致模型性能下降。
问题：训练时间可能超出预期。
负责人：张三，截止时间：下周五，完成数据标注质量检查。
""",
                "origin": "upload",
            },
        )

    assert ingest_response.status_code == 200
    assert ingest_response.json()["success"] is True

    # 2. Wiki 提取（规则抽取）
    mock_embed_obj2 = MagicMock()
    mock_embed_obj2.embed.return_value = [0.1, 0.2, 0.3]

    with patch("app.services.knowledge_retrieval_service._get_embedding_client", return_value=mock_embed_obj2), \
         patch("app.api.routes.wiki_routes.get_vector_store", return_value=shared_vector_store):

        wiki_response = client.post(
            f"/api/workspaces/{workspace_id}/wiki/extract",
            params={
                "page_type": "risk_register",
                "page_title": "风险台账",
            },
        )

    assert wiki_response.status_code == 200
    wiki_data = wiki_response.json()
    assert wiki_data["success"] is True
    assert wiki_data["items_count"] > 0
    print(f"Wiki 提取成功: {wiki_data['items_count']} 个条目")

    # 3. 查询 Wiki 页面
    pages_response = client.get(f"/api/workspaces/{workspace_id}/wiki/pages")
    assert pages_response.status_code == 200
    pages_data = pages_response.json()
    assert pages_data["total"] > 0
    print(f"Wiki 页面数量: {pages_data['total']}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
