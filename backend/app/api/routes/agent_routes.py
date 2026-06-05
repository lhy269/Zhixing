"""
Agent API Routes

Agent 相关的 HTTP 接口。
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...agents.supervisor import supervisor
from ...schemas.agent_schema import (
    AgentChatRequest,
    AgentChatResponse,
    AgentToolListResponse,
)
from ...schemas.agent_run_schema import (
    AgentRunResponse,
    AgentRunListResponse,
    ToolCallResponse,
)
from ...repositories.agent_run_repo import AgentRunRepository
from ...repositories.tool_call_repo import ToolCallRepository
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
    - **agent_run_id**: Agent 运行 ID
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
            agent_run_id=result.agent_run_id,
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


@router.get("/runs", response_model=AgentRunListResponse)
async def list_agent_runs(
    workspace_id: Optional[str] = Query(None, description="工作区 ID"),
    stage: Optional[str] = Query(None, description="阶段"),
    status_filter: Optional[str] = Query(None, alias="status", description="状态"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    db: Session = Depends(get_db),
):
    """
    查询 Agent 运行记录

    - **workspace_id**: 工作区 ID（可选）
    - **stage**: 阶段（可选）
    - **status**: 状态（可选）
    - **page**: 页码（默认 1）
    - **page_size**: 每页数量（默认 20）
    """
    try:
        agent_run_repo = AgentRunRepository(db)

        runs = agent_run_repo.get_by_workspace(
            workspace_id=workspace_id or "default",
            page=page,
            page_size=page_size,
            stage=stage,
            status=status_filter,
        )

        total = agent_run_repo.count_by_workspace(
            workspace_id=workspace_id or "default",
            stage=stage,
            status=status_filter,
        )

        return AgentRunListResponse(
            runs=[AgentRunResponse.from_orm(run) for run in runs],
            total=total,
            page=page,
            page_size=page_size,
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list agent runs: {str(e)}"
        )


@router.get("/runs/{run_id}", response_model=AgentRunResponse)
async def get_agent_run(
    run_id: str,
    db: Session = Depends(get_db),
):
    """
    获取 Agent 运行记录详情

    - **run_id**: 运行 ID
    """
    try:
        agent_run_repo = AgentRunRepository(db)
        run = agent_run_repo.get_by_id(run_id)

        if not run:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Agent run not found: {run_id}"
            )

        # 获取关联的 ToolCall 记录
        tool_call_repo = ToolCallRepository(db)
        tool_calls = tool_call_repo.get_by_agent_run(run_id)

        response = AgentRunResponse.from_orm(run)
        response.tool_calls = [ToolCallResponse.from_orm(tc) for tc in tool_calls]

        return response

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get agent run: {str(e)}"
        )
