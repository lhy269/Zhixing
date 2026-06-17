"""
Work Notes Structurer Service 测试
"""

import pytest
from app.services.work_notes_structurer_service import WorkNotesStructurerService, _parse_structured_response


class TestParseStructuredResponse:
    def test_valid_json(self):
        resp = '{"reading":["Self-RAG"],"implementation":["优化PDF检索"],"evaluation":[],"findings":[],"next_plan":[],"risks":[],"missing_information":[]}'
        result = _parse_structured_response(resp)
        assert result["reading"] == ["Self-RAG"]
        assert result["implementation"] == ["优化PDF检索"]

    def test_fenced_json(self):
        resp = '```json\n{"reading":["RAG-Fusion"],"implementation":[],"evaluation":["测了recall"],"findings":[],"next_plan":[],"risks":[],"missing_information":[]}\n```'
        result = _parse_structured_response(resp)
        assert result["reading"] == ["RAG-Fusion"]
        assert result["evaluation"] == ["测了recall"]

    def test_invalid_json_fallback(self):
        resp = "这是一段普通文本"
        result = _parse_structured_response(resp)
        assert "implementation" in result
        assert len(result["implementation"]) > 0

    def test_empty_input(self):
        svc = WorkNotesStructurerService()
        result = svc.structure("")
        assert result["missing_information"][0]  # 有提示
        assert result["implementation"] == []
        assert result["reading"] == []


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
