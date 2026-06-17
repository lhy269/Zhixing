"""
Memory Service

记忆提取服务。
"""

import uuid
import json
import logging
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from ..repositories.memory_repo import MemoryEventRepository, UserMemoryRepository
from ..repositories.conversation_turn_repo import ConversationTurnRepository
from ..repositories.task_plan_repo import TaskPlanRepository
from ..models.memory_event import MemoryEvent
from ..models.user_memory import UserMemory
from ..core.llm import llm_client
from ..prompts.memory_extraction_prompt import build_memory_extraction_prompt

logger = logging.getLogger(__name__)


class MemoryService:
    """记忆提取服务"""

    def __init__(self, db: Session):
        self.db = db
        self.event_repo = MemoryEventRepository(db)
        self.memory_repo = UserMemoryRepository(db)
        self.conversation_repo = ConversationTurnRepository(db)
        self.task_repo = TaskPlanRepository(db)

    def extract(
        self,
        workspace_id: str,
        conversation_limit: int = 20,
    ) -> Dict[str, Any]:
        """
        从对话和任务中提取记忆

        Args:
            workspace_id: 工作区 ID
            conversation_limit: 处理的对话数量限制

        Returns:
            Dict: 提取结果
        """
        # 1. 获取最近的对话
        conversations = self.conversation_repo.get_by_workspace(
            workspace_id=workspace_id,
            page=1,
            page_size=conversation_limit,
        )

        if not conversations:
            return {
                "success": True,
                "message": "暂无对话记录，无需提取记忆",
                "events_created": 0,
                "memories_created": 0,
            }

        # 2. 格式化对话历史
        conversation_history = self._format_conversations(conversations)

        # 3. 获取任务摘要
        task_summary = self._get_task_summary(workspace_id)

        # 4. 构建 prompt 并调用 LLM
        prompt = build_memory_extraction_prompt(
            conversation_history=conversation_history,
            task_summary=task_summary,
        )

        try:
            response = llm_client.chat(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2000,
                temperature=0.3,
            )

            # 5. 解析 JSON 响应
            extraction_data = self._parse_response(response)

            # 6. 保存 MemoryEvent
            events_created = 0
            for event_data in extraction_data.get("memory_events", []):
                event = MemoryEvent(
                    id=str(uuid.uuid4()),
                    workspace_id=workspace_id,
                    source_type="conversation",
                    source_id=conversations[0].id if conversations else None,
                    event_type=event_data.get("event_type", "insight"),
                    title=event_data.get("title", ""),
                    content=event_data.get("content", ""),
                    importance=event_data.get("importance", 0.5),
                    confidence=event_data.get("confidence", 0.5),
                    tags=event_data.get("tags", []),
                )
                self.event_repo.create(event)
                events_created += 1

            # 7. 保存 UserMemory
            memories_created = 0
            for memory_data in extraction_data.get("user_memories", []):
                memory = UserMemory(
                    id=str(uuid.uuid4()),
                    workspace_id=workspace_id,
                    memory_type=memory_data.get("memory_type", "preference"),
                    content=memory_data.get("content", ""),
                    evidence_source="conversation",
                    evidence_id=conversations[0].id if conversations else None,
                    confidence=memory_data.get("confidence", 0.5),
                )
                self.memory_repo.create(memory)
                memories_created += 1

            self.db.commit()

            return {
                "success": True,
                "events_created": events_created,
                "memories_created": memories_created,
            }

        except Exception as e:
            logger.error(f"记忆提取失败: {e}")
            return {
                "success": False,
                "error": f"记忆提取失败: {str(e)}",
            }

    def _format_conversations(self, conversations: list) -> str:
        """格式化对话历史"""
        parts = []
        for turn in conversations[:10]:
            role = "用户" if turn.role == "user" else "助手"
            parts.append(f"[{role}] {turn.content[:200]}")
        return "\n".join(parts)

    def _get_task_summary(self, workspace_id: str) -> str:
        """获取任务摘要"""
        task_plan = self.task_repo.get_latest_by_workspace(workspace_id)
        if not task_plan:
            return ""

        return f"任务计划：{task_plan.title}\n{task_plan.description or ''}"

    def record_usage(self, memory_id: str):
        """记录 memory 被使用。"""
        from datetime import datetime
        try:
            self.memory_repo.update(memory_id, last_used_at=datetime.utcnow())
        except Exception as e:
            logger.warning(f"Failed to record memory usage: {e}")

    def _parse_response(self, response: str) -> Dict[str, Any]:
        """解析 LLM 响应"""
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                json_str = response[json_start:json_end]
                return json.loads(json_str)
        except json.JSONDecodeError:
            pass

        return {
            "memory_events": [],
            "user_memories": [],
        }

    def get_events(
        self,
        workspace_id: str,
        event_type: str = None,
        page: int = 1,
        page_size: int = 50,
    ) -> Dict[str, Any]:
        """获取记忆事件列表"""
        events = self.event_repo.get_by_workspace(
            workspace_id=workspace_id,
            event_type=event_type,
            page=page,
            page_size=page_size,
        )

        total = self.event_repo.count_by_workspace(
            workspace_id=workspace_id,
            event_type=event_type,
        )

        return {
            "events": [
                {
                    "id": e.id,
                    "workspace_id": e.workspace_id,
                    "source_type": e.source_type,
                    "source_id": e.source_id,
                    "event_type": e.event_type,
                    "title": e.title,
                    "content": e.content,
                    "importance": e.importance,
                    "confidence": e.confidence,
                    "tags": e.tags,
                    "created_at": e.created_at.isoformat(),
                }
                for e in events
            ],
            "total": total,
        }

    def get_memories(
        self,
        workspace_id: str,
        memory_type: str = None,
        page: int = 1,
        page_size: int = 50,
    ) -> Dict[str, Any]:
        """获取用户记忆列表"""
        memories = self.memory_repo.get_by_workspace(
            workspace_id=workspace_id,
            memory_type=memory_type,
            page=page,
            page_size=page_size,
        )

        total = self.memory_repo.count_by_workspace(
            workspace_id=workspace_id,
            memory_type=memory_type,
        )

        return {
            "memories": [
                {
                    "id": m.id,
                    "workspace_id": m.workspace_id,
                    "memory_type": m.memory_type,
                    "content": m.content,
                    "evidence_source": m.evidence_source,
                    "evidence_id": m.evidence_id,
                    "confidence": m.confidence,
                    "created_at": m.created_at.isoformat(),
                    "updated_at": m.updated_at.isoformat(),
                }
                for m in memories
            ],
            "total": total,
        }
