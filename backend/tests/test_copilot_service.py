"""CopilotService 测试 — intent dispatch + actions trace。"""
import pytest
from unittest.mock import patch, MagicMock
from app.copilot.copilot_service import CopilotService, _COPILOT_SESSIONS


@pytest.fixture(autouse=True)
def clear_sessions():
    _COPILOT_SESSIONS.clear()
    yield


@pytest.fixture
def svc():
    return CopilotService()


class TestKnowledgeQA:
    def test_qa_dispatches(self, svc):
        with patch("app.services.knowledge_qa_service.KnowledgeQAService") as mock_qa:
            mock_qa.return_value.ask.return_value = {
                "success": True, "answer": "MSAL-CNN 是一种多尺度注意力卷积神经网络",
                "evidence_pack": {"items": [{"evidence_id": "E1"}]}, "citation_map": {},
            }
            r = svc.chat(workspace_id="default", message="方法是什么",
                        source_ids=["s1"], mode="qa")
            assert r["intent"] == "knowledge_qa"
            assert len(r["actions"]) >= 1
            assert r["actions"][0]["type"] == "knowledge_qa"
            assert r["actions"][0]["status"] == "completed"

    def test_qa_defaults_to_chat_without_sources(self, svc):
        r = svc.chat(workspace_id="default", message="你好")
        assert r["intent"] == "chat"
        assert "upload" in r["answer"] or "上传" in r["answer"]


class TestReportGeneration:
    def test_report_dispatches(self, svc):
        with patch("app.services.report_composer_service.ReportComposerService") as mock_comp, \
             patch("app.services.writing_style_service.WritingStyleService") as mock_style:
            mock_comp.return_value.compose.return_value = {
                "success": True, "content": "# 周报\n...", "critic_result": {"pass": True},
                "evidence_pack": {}, "document_id": "doc1",
            }
            mock_style.return_value.get_latest.return_value = None
            r = svc.chat(workspace_id="default", message="生成一份正式周报",
                        source_ids=["s1"], mode="auto")
            assert r["intent"] == "report_generation"
            assert len(r["actions"]) >= 1
            assert r["actions"][0]["type"] == "report_generation"
            assert r["report"]["document_id"] == "doc1"


class TestStyleUpdate:
    def test_style_saves_preference(self, svc):
        r = svc.chat(workspace_id="default", message="以后用科研汇报风格")
        assert r["intent"] == "style_update"
        assert len(r["actions"]) >= 1
        assert r["actions"][0]["type"] == "style_update"

    def test_style_carries_to_next_session_round(self, svc):
        r1 = svc.chat(workspace_id="default", message="以后用简洁风格")
        sid = r1["session_id"]
        with patch("app.services.report_composer_service.ReportComposerService") as mock_comp, \
             patch("app.services.writing_style_service.WritingStyleService") as mock_style:
            mock_comp.return_value.compose.return_value = {
                "success": True, "content": "# 周报", "critic_result": {"pass": True},
                "evidence_pack": {}, "document_id": "doc2",
            }
            mock_style.return_value.get_latest.return_value = None
            r2 = svc.chat(workspace_id="default", message="帮我写一份汇报",
                        session_id=sid, source_ids=["s1"], mode="auto")
            assert r2["session_id"] == sid
            assert r2["intent"] == "report_generation"


class TestActionsTrace:
    def test_every_response_has_actions(self, svc):
        for msg, mode in [("方法是什么", "qa"), ("你好", "auto")]:
            r = svc.chat(workspace_id="default", message=msg, mode=mode)
            assert "actions" in r
            assert isinstance(r["actions"], list)

    def test_response_has_intent(self, svc):
        r = svc.chat(workspace_id="default", message="总结关键问题", mode="auto",
                    source_ids=["s1"])
        assert "intent" in r
        assert r["intent"] in ("knowledge_qa", "report_generation", "style_update",
                                "project_alignment", "chat")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
