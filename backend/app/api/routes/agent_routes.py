"""
Agent API Routes

Agent 相关的 HTTP 接口。
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...agents.supervisor import supervisor
from ...schemas.agent_schema import (
    AgentChatRequest,
    AgentChatResponse,
    AgentToolListResponse,
)
from ...tools.registry import tool_registry

router = APIRouter(prefix="/api/agent", tags=["agent"])


@router.post("/chat", response_model=AgentChatResponse)
async def agent_chat(
    request: AgentChatRequest,
    db: Session = Depends(get_db),
):
    """
    Agent 聊天接口

    - **message**: 用户输入（必填）
    - **workspace_id**: 工作区 ID（可选，默认 "default"）

    返回：
    - **response**: 回复内容
    - **intent**: 识别的意图
    - **tool_called**: 调用的工具列表
    - **tool_results**: 工具执行结果
    - **reasoning_summary**: 推理摘要
    - **consistency_score**: 一致性分数
    """
    try:
        result = supervisor.run(
            message=request.message,
            workspace_id=request.workspace_id,
        )

        return AgentChatResponse(
            success=result.success,
            response=result.response,
            intent=result.intent,
            tool_called=result.tool_called,
            tool_results=result.tool_results,
            reasoning_summary=result.reasoning_summary,
            consistency_score=result.consistency_score,
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Agent execution failed: {str(e)}"
        )


@router.get("/tools", response_model=AgentToolListResponse)
async def list_tools():
    """
    列出所有可用工具

    返回：
    - **tools**: 工具列表
    - **total**: 工具总数
    """
    tools = tool_registry.list_tools()
    return AgentToolListResponse(
        tools=tools,
        total=len(tools),
    )
