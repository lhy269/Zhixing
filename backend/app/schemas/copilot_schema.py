"""Copilot API schemas."""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel


class CopilotChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    source_ids: Optional[List[str]] = None
    mode: str = "auto"
    top_k: int = 5
    use_writing_style: bool = True
    requirements: str = ""


class CopilotChatResponse(BaseModel):
    success: bool
    session_id: str
    intent: str
    answer: str
    actions: List[Dict[str, Any]] = []
    evidence_pack: Dict[str, Any] = {}
    citation_map: Dict[str, Any] = {}
    report: Dict[str, Any] = {}
    plan: Dict[str, Any] = {}
