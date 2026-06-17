"""Skill API routes."""

import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, Optional

from ...skills.registry import skill_registry

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/workspaces/{workspace_id}/skills",
    tags=["skills"],
)


class SkillExecuteRequest(BaseModel):
    arguments: Dict[str, Any] = {}


@router.get("")
def list_skills(workspace_id: str):
    """列出所有可用 Skill。"""
    return {"skills": skill_registry.list_skills()}


@router.post("/{skill_name}/execute")
def execute_skill(workspace_id: str, skill_name: str, request: SkillExecuteRequest):
    """执行 Skill。"""
    skill = skill_registry.get(skill_name)
    if not skill:
        raise HTTPException(status_code=404, detail=f"Skill not found: {skill_name}")

    result = skill_registry.execute(skill_name, workspace_id, **request.arguments)
    return {
        "success": result.success,
        "skill": skill_name,
        "data": result.data,
        "error": result.error,
    }
