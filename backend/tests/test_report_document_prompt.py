from datetime import datetime
from types import SimpleNamespace

from backend.app.prompts.report_document_prompt import build_report_document_prompt
from backend.app.schemas.report_document_schema import ReportDocumentResponse
from backend.app.services.report_document_service import ReportDocumentService
from backend.app.services import report_document_service as report_service_module


def test_report_prompt_includes_work_summary_and_style_rules():
    prompt = build_report_document_prompt(
        workspace_summary="目标：DAS 开集识别",
        paper_notes_summary="论文笔记",
        task_plan_summary="任务计划",
        code_plan_summary="代码规划",
        title="阶段性汇报",
        requirements="突出风险",
        work_summary="本阶段看了三篇论文。",
        writing_style='{"tone":"正式技术汇报","rules":["结论先行"]}',
    )

    assert "本阶段看了三篇论文。" in prompt
    assert "正式技术汇报" in prompt
    assert "结论先行" in prompt
    assert "专业润色" in prompt


def test_report_create_payload_matches_response_schema():
    payload = {
        "success": True,
        "id": "report-1",
        "document_id": "report-1",
        "workspace_id": "workspace-1",
        "title": "阶段性汇报",
        "content": [{"heading": "阶段进展", "content": "完成写作风格分析。"}],
        "paper_count": 0,
        "created_at": "2026-06-06T00:00:00",
    }

    response = ReportDocumentResponse(**payload)

    assert response.id == "report-1"


def test_report_service_generate_payload_matches_response_schema(monkeypatch):
    service = object.__new__(ReportDocumentService)
    service.db = SimpleNamespace(commit=lambda: None)
    service.workspace_repo = SimpleNamespace(
        get_by_id=lambda workspace_id: SimpleNamespace(
            name="测试工作区",
            description="",
            goal="完成汇报生成",
            current_progress="",
            constraints="",
            next_plan="",
        )
    )
    service.paper_note_repo = SimpleNamespace(get_by_workspace=lambda workspace_id: [])
    service.task_plan_repo = SimpleNamespace(get_latest_by_workspace=lambda workspace_id: None)
    service.task_item_repo = SimpleNamespace(get_by_plan=lambda plan_id: [])
    service.code_plan_repo = SimpleNamespace(get_latest_by_workspace=lambda workspace_id: None)
    service.template_repo = SimpleNamespace(get_by_id=lambda template_id: None)
    service.memory_repo = SimpleNamespace(get_by_workspace=lambda **kwargs: [])

    def create_document(document):
        document.created_at = datetime(2026, 6, 6)
        return document

    service.document_repo = SimpleNamespace(create=create_document)
    mock_llm = SimpleNamespace(
        chat=lambda **kwargs: '{"title":"阶段性汇报","sections":[{"heading":"阶段进展","content":"完成风格学习。"}]}'
    )
    monkeypatch.setattr(
        report_service_module,
        "_get_llm_client",
        lambda: mock_llm,
    )

    result = service.generate(workspace_id="workspace-1", title="阶段性汇报")

    response = ReportDocumentResponse(**result)
    assert response.id == result["document_id"]
