"""Copilot API routes."""
from fastapi import APIRouter
from ...schemas.copilot_schema import CopilotChatRequest, CopilotChatResponse
from ...copilot.copilot_service import copilot_service

router = APIRouter(
    prefix="/api/workspaces/{workspace_id}/copilot",
    tags=["copilot"],
)


@router.post("/chat", response_model=CopilotChatResponse)
def copilot_chat(workspace_id: str, request: CopilotChatRequest):
    """
    统一 Copilot 对话入口。

    后端根据用户输入 + mode 判断 intent，调用已有 Service 并返回 actions trace。
    """
    result = copilot_service.chat(
        workspace_id=workspace_id,
        message=request.message,
        session_id=request.session_id,
        source_ids=request.source_ids,
        mode=request.mode,
        top_k=request.top_k,
        use_writing_style=request.use_writing_style,
        requirements=request.requirements,
    )
    return CopilotChatResponse(**result)
