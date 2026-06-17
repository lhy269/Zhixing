"""
Writing style analysis service.
"""

import json
import uuid
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from ..core.llm import llm_client
from ..models.user_memory import UserMemory
from ..prompts.writing_style_prompt import build_writing_style_prompt
from ..repositories.memory_repo import UserMemoryRepository


def parse_style_response(response: str) -> Dict[str, Any]:
    """Parse LLM style JSON, including fenced JSON blocks."""
    json_start = response.find("{")
    json_end = response.rfind("}") + 1
    if json_start >= 0 and json_end > json_start:
        try:
            data = json.loads(response[json_start:json_end])
            return {
                "tone": data.get("tone", ""),
                "structure": data.get("structure", ""),
                "sentence_style": data.get("sentence_style", ""),
                "phrases": data.get("phrases", []),
                "rules": data.get("rules", []),
                "avoid": data.get("avoid", []),
            }
        except json.JSONDecodeError:
            pass

    return {
        "tone": "未识别",
        "structure": "",
        "sentence_style": "",
        "phrases": [],
        "rules": [],
        "avoid": [],
    }


class WritingStyleService:
    """Analyze and store report writing style profiles."""

    def __init__(self, db: Session):
        self.db = db
        self.memory_repo = UserMemoryRepository(db)

    def analyze(
        self,
        workspace_id: str,
        markdown: str,
        source_name: str,
    ) -> Dict[str, Any]:
        prompt = build_writing_style_prompt(markdown)
        response = llm_client.chat(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1600,
            temperature=0.2,
        )
        profile = parse_style_response(response)
        memory = UserMemory(
            id=str(uuid.uuid4()),
            workspace_id=workspace_id,
            memory_type="writing_style",
            content=json.dumps(profile, ensure_ascii=False),
            evidence_source="writing_sample",
            evidence_id=source_name[:36],
            confidence=0.8,
        )
        self.memory_repo.create(memory)
        self.db.commit()
        return {
            "success": True,
            "profile": profile,
            "memory_id": memory.id,
            "source_name": source_name,
        }

    def get_latest(self, workspace_id: str) -> Optional[Dict[str, Any]]:
        memories = self.memory_repo.get_by_workspace(
            workspace_id=workspace_id,
            memory_type="writing_style",
            page=1,
            page_size=1,
        )
        if not memories:
            return None
        memory = memories[0]
        try:
            profile = json.loads(memory.content)
        except json.JSONDecodeError:
            profile = {"tone": memory.content}
        return {
            "id": memory.id,
            "workspace_id": memory.workspace_id,
            "profile": profile,
            "evidence_source": memory.evidence_source,
            "evidence_id": memory.evidence_id,
            "confidence": memory.confidence,
            "created_at": memory.created_at.isoformat(),
            "updated_at": memory.updated_at.isoformat(),
        }
