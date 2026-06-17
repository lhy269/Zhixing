"""
Progress Service 测试

测试任务创建/更新/查询 + 防重复提交。
"""

import pytest
from app.services.progress_service import ProgressService


class TestProgressService:
    def test_create_and_get(self):
        task_id = ProgressService.create_task("pdf_index", {"title": "test"})
        assert task_id is not None
        task = ProgressService.get(task_id)
        assert task is not None
        assert task["type"] == "pdf_index"
        assert task["status"] == "pending"

    def test_update_progress(self):
        task_id = ProgressService.create_task("pdf_index")
        ProgressService.update(task_id, status="running", progress=45, message="Chunking...")
        task = ProgressService.get(task_id)
        assert task["status"] == "running"
        assert task["progress"] == 45

    def test_complete(self):
        task_id = ProgressService.create_task("report")
        ProgressService.update(task_id, status="completed", progress=100, result={"doc_id": "x"})
        task = ProgressService.get(task_id)
        assert task["status"] == "completed"

    def test_fail_with_error(self):
        task_id = ProgressService.create_task("pdf_index")
        ProgressService.update(task_id, status="failed", error="Parse error")
        task = ProgressService.get(task_id)
        assert task["status"] == "failed"
        assert task["error"] == "Parse error"

    def test_unknown_task(self):
        assert ProgressService.get("nonexistent") is None

    def test_progress_clamped(self):
        task_id = ProgressService.create_task("test")
        ProgressService.update(task_id, progress=150)
        assert ProgressService.get(task_id)["progress"] == 100
        ProgressService.update(task_id, progress=-10)
        assert ProgressService.get(task_id)["progress"] == 0

    def test_dedup(self):
        import uuid
        key = f"dedup_test_{uuid.uuid4().hex[:8]}"
        assert ProgressService.is_duplicate(key) is False
        assert ProgressService.is_duplicate(key) is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
