"""
Progress Service

基于 Redis 的任务进度追踪。
"""

import json
import uuid
import logging
from typing import Dict, Any, Optional
from datetime import datetime

from ..core.redis import cache_get, cache_set, cache_delete

logger = logging.getLogger(__name__)

TASK_PREFIX = "task:"
TASK_TTL = 86400  # 24 hours


class ProgressService:
    """任务进度服务。"""

    @staticmethod
    def create_task(task_type: str, metadata: dict = None) -> str:
        """创建任务并返回 task_id。"""
        task_id = str(uuid.uuid4())
        task = {
            "task_id": task_id,
            "type": task_type,
            "status": "pending",
            "progress": 0,
            "message": "Task created",
            "error": None,
            "result": None,
            "metadata": metadata or {},
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
        }
        cache_set(f"{TASK_PREFIX}{task_id}", json.dumps(task, ensure_ascii=False), TASK_TTL)
        logger.info(f"Task created: {task_id} ({task_type})")
        return task_id

    @staticmethod
    def update(task_id: str, status: str = None, progress: int = None,
               message: str = None, error: str = None, result: dict = None):
        """更新任务状态。"""
        key = f"{TASK_PREFIX}{task_id}"
        raw = cache_get(key)
        if raw is None:
            logger.warning(f"Task not found: {task_id}")
            return

        task = json.loads(raw)
        if status is not None:
            task["status"] = status
        if progress is not None:
            task["progress"] = min(max(progress, 0), 100)
        if message is not None:
            task["message"] = message
        if error is not None:
            task["error"] = error
        if result is not None:
            task["result"] = result
        task["updated_at"] = datetime.utcnow().isoformat()

        cache_set(key, json.dumps(task, ensure_ascii=False), TASK_TTL)

    @staticmethod
    def get(task_id: str) -> Optional[Dict[str, Any]]:
        """获取任务状态。"""
        raw = cache_get(f"{TASK_PREFIX}{task_id}")
        if raw is None:
            return None
        return json.loads(raw)

    @staticmethod
    def is_duplicate(dedup_key: str, window_seconds: int = 300) -> bool:
        """
        防重复提交检查。

        Args:
            dedup_key: 去重键（如 pdf_path 的 hash）
            window_seconds: 去重窗口
        """
        r = cache_get(f"dedup:{dedup_key}")
        if r is not None:
            return True
        cache_set(f"dedup:{dedup_key}", "1", window_seconds)
        return False
