"""
Memory Context Service

根据任务类型加载相关 memory，注入到 Agent 决策和生成流程。
"""

import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session

from ..repositories.memory_repo import MemoryEventRepository, UserMemoryRepository

logger = logging.getLogger(__name__)

# 任务类型 → 需要的 memory 类型
TASK_MEMORY_MAP = {
    "paper_qa": {
        "memory_types": ["project_context"],
        "event_types": ["decision", "insight", "milestone", "risk"],
        "max_items": 3,
    },
    "report_generation": {
        "memory_types": ["writing_style", "project_milestone"],
        "event_types": ["milestone", "decision"],
        "max_items": 5,
    },
    "task_planning": {
        "memory_types": ["project_context"],
        "event_types": ["decision", "risk", "milestone"],
        "max_items": 5,
    },
    "project_alignment": {
        "memory_types": ["project_context"],
        "event_types": ["decision", "insight", "risk"],
        "max_items": 5,
    },
    "default": {
        "memory_types": [],
        "event_types": ["decision"],
        "max_items": 2,
    },
}


class MemoryContextService:
    """
    根据任务类型加载相关 memory。

    三类 Memory：
    - UserMemory：用户偏好/写作风格/工作流偏好
    - MemoryEvent：项目关键事件（决策/风险/里程碑）
    - WorkflowSession：当前工作流状态（通过现有 service）
    """

    def __init__(self, db: Session):
        self.db = db
        self.memory_repo = UserMemoryRepository(db)
        self.event_repo = MemoryEventRepository(db)

    def build_context(
        self,
        workspace_id: str,
        task_type: str = "default",
    ) -> Dict[str, Any]:
        """
        根据任务类型构建 memory context。

        Returns:
            {
                "user_memories": list[dict],
                "project_events": list[dict],
                "context_text": str,  # 可直接注入 prompt 的文本
            }
        """
        config = TASK_MEMORY_MAP.get(task_type, TASK_MEMORY_MAP["default"])

        # 1. UserMemory（按类型过滤，仅 active）
        user_memories = []
        for mem_type in config["memory_types"]:
            mems = self.memory_repo.get_by_workspace(
                workspace_id=workspace_id,
                memory_type=mem_type,
                page=1,
                page_size=config["max_items"],
            )
            for m in mems:
                if getattr(m, "status", "active") == "archived":
                    continue
                try:
                    content = json.loads(m.content) if m.content.startswith("{") else m.content
                except json.JSONDecodeError:
                    content = m.content
                user_memories.append({
                    "id": m.id,
                    "memory_type": m.memory_type,
                    "content": content,
                    "confidence": m.confidence,
                    "user_confirmed": getattr(m, "user_confirmed", 0),
                })

        # 2. MemoryEvent（按 event_type 过滤）
        events = []
        for event_type in config["event_types"]:
            evts = self.event_repo.get_by_workspace(
                workspace_id=workspace_id,
                event_type=event_type,
                page=1,
                page_size=config["max_items"],
            )
            for e in evts:
                events.append({
                    "id": e.id,
                    "event_type": e.event_type,
                    "title": e.title,
                    "content": e.content,
                    "importance": e.importance,
                })

        # 3. 构建 context text
        context_text = self._format_context(user_memories, events)

        logger.info(
            f"Memory context built for {task_type}: "
            f"{len(user_memories)} memories, {len(events)} events"
        )

        return {
            "user_memories": user_memories,
            "project_events": events,
            "context_text": context_text,
        }

    def record_usage(self, memory_id: str):
        """标记 memory 被使用。"""
        try:
            self.memory_repo.update(memory_id, last_used_at=datetime.utcnow())
        except Exception as e:
            logger.warning(f"Failed to record memory usage: {e}")

    def _format_context(self, memories: List[Dict], events: List[Dict]) -> str:
        parts = []

        if memories:
            parts.append("## 用户偏好与历史\n")
            for m in memories:
                mem_type = m.get("memory_type", "")
                content = m.get("content", "")
                if isinstance(content, dict):
                    tone = content.get("tone", "")
                    structure = content.get("structure", "")
                    rules = content.get("rules", [])
                    content_str = f"语气: {tone}; 结构: {structure}"
                    if rules:
                        content_str += f"; 规则: {', '.join(rules[:3])}"
                else:
                    content_str = str(content)[:300]
                confidence = m.get("confidence", 0)
                confirmed = "✓" if m.get("user_confirmed", 0) > 0 else "?"
                parts.append(f"- [{mem_type}] {confirmed} (置信度:{confidence:.0%}) {content_str}")

        if events:
            parts.append("\n## 项目关键事件\n")
            for e in sorted(events, key=lambda x: x.get("importance", 0), reverse=True):
                parts.append(f"- [{e['event_type']}] {e['title']}: {e['content'][:200]}")

        return "\n".join(parts) if parts else ""
