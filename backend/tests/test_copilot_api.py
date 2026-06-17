"""Copilot API 测试 — FastAPI TestClient。"""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.copilot.copilot_service import _COPILOT_SESSIONS


@pytest.fixture(autouse=True)
def clear_sessions():
    _COPILOT_SESSIONS.clear()
    yield


@pytest.fixture
def client():
    return TestClient(app)


class TestCopilotAPI:
    def test_chat_returns_success(self, client):
        r = client.post(
            "/api/workspaces/default/copilot/chat",
            json={"message": "你好", "mode": "auto"},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["success"] is True
        assert "session_id" in data
        assert "intent" in data
        assert "actions" in data

    def test_chat_qa_with_sources(self, client):
        r = client.post(
            "/api/workspaces/default/copilot/chat",
            json={"message": "方法是什么", "source_ids": ["s1"], "mode": "qa"},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["intent"] == "knowledge_qa"

    def test_chat_report_intent(self, client):
        r = client.post(
            "/api/workspaces/default/copilot/chat",
            json={"message": "帮我写一份正式周报", "mode": "auto", "source_ids": ["s1"]},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["intent"] == "report_generation"

    def test_two_rounds_same_session(self, client):
        r1 = client.post(
            "/api/workspaces/default/copilot/chat",
            json={"message": "以后用简洁风格"},
        )
        sid = r1.json()["session_id"]

        r2 = client.post(
            "/api/workspaces/default/copilot/chat",
            json={"message": "生成周报", "session_id": sid, "mode": "auto"},
        )
        assert r2.json()["session_id"] == sid

    def test_mode_override(self, client):
        r = client.post(
            "/api/workspaces/default/copilot/chat",
            json={"message": "你好", "mode": "report", "source_ids": ["s1"]},
        )
        assert r.json()["intent"] == "report_generation"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
