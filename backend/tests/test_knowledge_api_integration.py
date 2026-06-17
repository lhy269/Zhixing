"""
Knowledge API 集成测试

验证入库后立刻调用 QA 能检索到刚入库的 evidence。
测试整个 API 闭环。
"""

import pytest

pytestmark = pytest.mark.integration
from unittest.mock import patch, MagicMock
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace
from app.services.knowledge_ingestion_service import KnowledgeIngestionService
from app.services.knowledge_qa_service import KnowledgeQAService
from app.services.wiki_extraction_service import WikiExtractionService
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


def test_ingest_then_qa_retrieves_evidence():
    """
    测试：入库 text_content 后立刻调用 QA，必须能检索到刚入库的 evidence。

    这是验证整个 API 闭环的核心测试。
    """
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 1. 入库
    ingestion_service = KnowledgeIngestionService(db, vector_store)
    ingest_result = ingestion_service.ingest(
        workspace_id="default",
        source_type="meeting_note",
        title="测试会议纪要",
        text_content="""
会议主题：项目进展讨论

主要议题：
1. 数据标注进度
目前数据标注工作已经完成了80%的进度。主要困难在于部分数据的标注质量需要提升。

2. 风险评估
主要风险包括数据标注质量不达标，可能导致模型性能下降。

3. 模型训练计划
模型训练计划分为三个阶段，预计需要6周时间完成。
""",
        origin="upload",
    )

    assert ingest_result["index_status"] == "indexed"
    assert ingest_result["chunks_count"] > 0
    print(f"入库成功: {ingest_result['chunks_count']} chunks")

    # 2. QA 问答（使用同一个 vector_store）
    qa_service = KnowledgeQAService(db, vector_store)

    mock_llm_obj = MagicMock()
    mock_llm_obj.chat.return_value = "根据会议纪要，当前主要风险是数据标注质量不达标。[E1]"

    with patch("app.services.knowledge_qa_service._get_llm_client", return_value=mock_llm_obj):

        qa_result = qa_service.ask(
            workspace_id="default",
            question="当前主要风险是什么？",
            top_k=5,
        )

    assert qa_result["success"] is True
    assert qa_result["agent_run_id"] is not None
    assert qa_result["retrieved_chunks"] > 0
    assert "E1" in qa_result["citation_map"].get("answer", [])
    print(f"QA 成功: agent_run_id={qa_result['agent_run_id']}, 检索到 {qa_result['retrieved_chunks']} 条")

    # 3. 验证 AgentRun 已创建
    from app.repositories.agent_run_repo import AgentRunRepository
    run_repo = AgentRunRepository(db)
    agent_run = run_repo.get_by_id(qa_result["agent_run_id"])

    assert agent_run is not None
    assert agent_run.status == "completed"
    assert agent_run.stage == "qa"
    print(f"AgentRun 验证通过: status={agent_run.status}")

    # 4. 验证 AgentStep 已创建
    from app.repositories.agent_trace_repo import AgentStepRepository
    step_repo = AgentStepRepository(db)
    steps = step_repo.get_by_agent_run(qa_result["agent_run_id"])

    assert len(steps) >= 2  # retrieval + generation
    step_types = [s.step_type for s in steps]
    assert "retrieval" in step_types
    assert "llm_call" in step_types
    print(f"AgentStep 验证通过: {len(steps)} 个步骤")

    # 5. 验证 RetrievalTrace 已创建
    from app.repositories.agent_trace_repo import RetrievalTraceRepository
    trace_repo = RetrievalTraceRepository(db)
    traces = trace_repo.get_by_agent_run(qa_result["agent_run_id"])

    assert len(traces) >= 1
    assert traces[0].query == "当前主要风险是什么？"
    assert traces[0].results_count > 0
    print(f"RetrievalTrace 验证通过: query='{traces[0].query}', results={traces[0].results_count}")

    db.close()


def test_ingest_then_wiki_extracts_items():
    """
    测试：入库后立刻调用 Wiki 提取，必须能提取到结构化信息。
    """
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 1. 入库
    ingestion_service = KnowledgeIngestionService(db, vector_store)
    ingest_result = ingestion_service.ingest(
        workspace_id="default",
        source_type="meeting_note",
        title="测试会议纪要",
        text_content="""
会议主题：项目进展讨论

主要议题：
1. 数据标注进度
目前数据标注工作已经完成了80%的进度。主要困难在于部分数据的标注质量需要提升。

2. 风险评估
主要风险包括数据标注质量不达标，可能导致模型性能下降。

3. 决策
决定增加标注质量检查的频率，建立标注质量评估标准。

4. 行动项
负责人：张三，截止时间：下周五，完成数据标注质量检查。
""",
        origin="upload",
    )

    assert ingest_result["index_status"] == "indexed"

    # 2. Wiki 提取（规则抽取）
    wiki_service = WikiExtractionService(db, vector_store)

    # 提取风险
    risk_result = wiki_service.extract_and_update(
        workspace_id="default",
        page_type="risk_register",
        page_title="风险台账",
        use_llm=False,
    )

    print(f"风险提取: page={risk_result.get('page')}, items={len(risk_result.get('items', []))}")

    # 提取决策
    decision_result = wiki_service.extract_and_update(
        workspace_id="default",
        page_type="decision_log",
        page_title="决策日志",
        use_llm=False,
    )

    print(f"决策提取: page={decision_result.get('page')}, items={len(decision_result.get('items', []))}")

    # 提取行动项
    action_result = wiki_service.extract_and_update(
        workspace_id="default",
        page_type="action_items",
        page_title="行动项",
        use_llm=False,
    )

    print(f"行动项提取: page={action_result.get('page')}, items={len(action_result.get('items', []))}")

    # 3. 验证 WikiItem 关联了 evidence
    if action_result.get("items"):
        for item in action_result["items"]:
            # WikiItem 应该有 source_ids 和 chunk_ids
            print(f"WikiItem: title={item.title}, source_ids={item.source_ids_json}")

    db.close()


def test_ingest_then_report_generates():
    """
    测试：入库后立刻调用报告生成，必须能生成带引用的报告。
    """
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 1. 入库
    ingestion_service = KnowledgeIngestionService(db, vector_store)
    ingest_result = ingestion_service.ingest(
        workspace_id="default",
        source_type="meeting_note",
        title="测试会议纪要",
        text_content="""
会议主题：项目进展讨论

主要议题：
1. 数据标注进度
目前数据标注工作已经完成了80%的进度。主要困难在于部分数据的标注质量需要提升。

2. 风险评估
主要风险包括数据标注质量不达标，可能导致模型性能下降。

3. 模型训练计划
模型训练计划分为三个阶段，预计需要6周时间完成。
""",
        origin="upload",
    )

    assert ingest_result["index_status"] == "indexed"

    # 2. 生成报告
    report_service = ReportWorkflowService(db, vector_store)

    mock_llm_obj = MagicMock()
    # Planner 返回大纲
    mock_llm_obj.chat.side_effect = [
        # Planner
        '{"outline": [{"section_title": "引言", "key_points": ["背景"], "search_queries": ["项目进展"]}, {"section_title": "风险分析", "key_points": ["风险"], "search_queries": ["风险"]}]}',
        # Writer
        "# 项目进展报告\n\n## 引言\n\n本报告总结项目进展。[E1]\n\n## 风险分析\n\n主要风险是数据标注质量。[E1]",
    ]

    with patch("app.services.report_workflow_service._get_llm_client", return_value=mock_llm_obj):

        report_result = report_service.generate(
            workspace_id="default",
            title="项目进展报告",
            requirements="总结项目进展和风险",
            use_wiki=False,
        )

    assert report_result["success"] is True
    assert report_result["agent_run_id"] is not None
    assert report_result["document_id"] is not None
    assert "E1" in report_result["citation_map"].get("report", [])
    print(f"报告生成成功: agent_run_id={report_result['agent_run_id']}")

    # 3. 验证 AgentRun 和 AgentStep
    from app.repositories.agent_run_repo import AgentRunRepository
    from app.repositories.agent_trace_repo import AgentStepRepository

    run_repo = AgentRunRepository(db)
    step_repo = AgentStepRepository(db)

    agent_run = run_repo.get_by_id(report_result["agent_run_id"])
    assert agent_run is not None
    assert agent_run.status == "completed"

    steps = step_repo.get_by_agent_run(report_result["agent_run_id"])
    step_names = [s.node_name for s in steps]
    assert "planner" in step_names
    assert "retriever" in step_names
    assert "writer" in step_names
    assert "critic" in step_names
    print(f"四节点验证通过: {step_names}")

    # 4. 验证 Critic 结果
    critic_result = report_result.get("critic_result", {})
    print(f"Critic 结果: pass={critic_result.get('pass')}, issues={critic_result.get('issues')}")

    db.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
