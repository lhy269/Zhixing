"""
Paper QA API Routes

单篇文献问答相关的 HTTP 接口。
"""

import uuid
import time
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...services.paper_qa_service import PaperQAService
from ...models.agent_run import AgentRun
from ...models.tool_call import ToolCall
from ...repositories.agent_run_repo import AgentRunRepository
from ...repositories.tool_call_repo import ToolCallRepository

router = APIRouter(prefix="/api/papers", tags=["paper-qa"])


class PaperQARequest(BaseModel):
    """论文问答请求"""
    question: str = Field(..., min_length=1, max_length=2000, description="用户问题")
    workspace_id: str = Field(default="default", description="工作区 ID")
    top_k: int = Field(default=5, ge=1, le=20, description="检索的 chunk 数量")


class PaperQAResponse(BaseModel):
    """论文问答响应"""
    success: bool
    paper_id: str
    question: str
    answer: str
    retrieved_chunks: int
    sources: list
    agent_run_id: Optional[str] = None


class ConversationItem(BaseModel):
    """对话记录"""
    id: str
    role: str
    content: str
    created_at: str


@router.post("/{paper_id}/qa", response_model=PaperQAResponse)
async def paper_qa(
    paper_id: str,
    request: PaperQARequest,
    db: Session = Depends(get_db),
):
    """
    单篇文献问答

    - **paper_id**: 论文 ID
    - **question**: 用户问题
    - **workspace_id**: 工作区 ID（可选）
    - **top_k**: 检索的 chunk 数量（默认 5）
    """
    agent_run_id = None

    try:
        # 1. 创建 AgentRun 记录
        agent_run_repo = AgentRunRepository(db)
        agent_run = AgentRun(
            id=str(uuid.uuid4()),
            workspace_id=request.workspace_id,
            stage="qa",
            input_message=request.question,
        )
        agent_run_repo.create(agent_run)
        agent_run_repo.started(agent_run.id)
        agent_run_id = agent_run.id
        db.commit()

        # 2. 执行 Paper QA
        qa_service = PaperQAService(db)
        result = qa_service.ask(
            paper_id=paper_id,
            question=request.question,
            workspace_id=request.workspace_id,
            top_k=request.top_k,
        )

        # 3. 更新 AgentRun 记录
        if result["success"]:
            agent_run_repo.complete(
                agent_run_id,
                output_response=result["answer"],
                tool_called=["rag_retriever", "llm_chat"],
                reasoning_summary=f"检索到 {result['retrieved_chunks']} 个相关片段",
            )
        else:
            agent_run_repo.fail(agent_run_id, result.get("error", "Unknown error"))

        db.commit()

        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=result["error"],
            )

        result["agent_run_id"] = agent_run_id
        return PaperQAResponse(**result)

    except HTTPException:
        if agent_run_id:
            agent_run_repo.fail(agent_run_id, "HTTP Exception")
            db.commit()
        raise
    except Exception as e:
        if agent_run_id:
            agent_run_repo.fail(agent_run_id, str(e))
            db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Paper QA failed: {str(e)}"
        )


@router.get("/{paper_id}/conversation", response_model=List[ConversationItem])
async def get_paper_conversation(
    paper_id: str,
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(50, ge=1, le=200, description="每页数量"),
    db: Session = Depends(get_db),
):
    """
    获取论文的对话历史

    - **paper_id**: 论文 ID
    - **page**: 页码（默认 1）
    - **page_size**: 每页数量（默认 50）
    """
    try:
        qa_service = PaperQAService(db)
        conversations = qa_service.get_paper_conversation(
            paper_id=paper_id,
            page=page,
            page_size=page_size,
        )

        return [ConversationItem(**item) for item in conversations]

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get conversation: {str(e)}"
        )
