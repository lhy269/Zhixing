"""
ReportDocument API Routes

汇报文档相关的 HTTP 接口。
"""

import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...services.report_document_service import ReportDocumentService
from ...services.report_workflow_service import ReportWorkflowService
from ...schemas.report_document_schema import (
    ReportDocumentCreateRequest,
    ReportDocumentResponse,
    ReportDocumentListResponse,
)
from ...models.agent_run import AgentRun
from ...repositories.agent_run_repo import AgentRunRepository
from ...core.vector_store_factory import get_vector_store

router = APIRouter(prefix="/api/workspaces", tags=["reports"])


@router.post("/{workspace_id}/reports", response_model=ReportDocumentResponse)
async def create_report(
    workspace_id: str,
    request: ReportDocumentCreateRequest,
    db: Session = Depends(get_db),
):
    """
    生成汇报文档

    - **workspace_id**: 工作区 ID
    - **template_id**: 模板 ID（可选）
    - **title**: 文档标题
    - **requirements**: 额外需求
    """
    agent_run_id = None

    try:
        # 1. 创建 AgentRun 记录
        agent_run_repo = AgentRunRepository(db)
        agent_run = AgentRun(
            id=str(uuid.uuid4()),
            workspace_id=workspace_id,
            stage="planning",
            input_message=f"生成汇报文档: {request.title}",
        )
        agent_run_repo.create(agent_run)
        agent_run_repo.started(agent_run.id)
        agent_run_id = agent_run.id
        db.commit()

        # 2. 生成汇报文档
        report_service = ReportDocumentService(db)
        result = report_service.generate(
            workspace_id=workspace_id,
            template_id=request.template_id,
            title=request.title,
            requirements=request.requirements,
            work_summary=request.work_summary,
            use_writing_style=request.use_writing_style,
        )

        # 3. 更新 AgentRun 记录
        if result["success"]:
            agent_run_repo.complete(
                agent_run_id,
                output_response=f"汇报文档生成完成: {result['title']}",
                tool_called=["report_generation"],
                reasoning_summary=f"引用了 {result['paper_count']} 篇论文",
            )
        else:
            agent_run_repo.fail(agent_run_id, result.get("error", "Unknown error"))

        db.commit()

        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=result["error"],
            )

        return ReportDocumentResponse(**result)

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
            detail=f"Report generation failed: {str(e)}"
        )


@router.get("/{workspace_id}/reports", response_model=ReportDocumentListResponse)
async def list_reports(
    workspace_id: str,
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    db: Session = Depends(get_db),
):
    """
    获取工作区的汇报文档列表

    - **workspace_id**: 工作区 ID
    - **page**: 页码（默认 1）
    - **page_size**: 每页数量（默认 20）
    """
    try:
        report_service = ReportDocumentService(db)
        result = report_service.get_documents(
            workspace_id=workspace_id,
            page=page,
            page_size=page_size,
        )

        return ReportDocumentListResponse(**result)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list reports: {str(e)}"
        )


@router.get("/{workspace_id}/reports/{document_id}", response_model=ReportDocumentResponse)
async def get_report(
    workspace_id: str,
    document_id: str,
    db: Session = Depends(get_db),
):
    """
    获取汇报文档详情

    - **workspace_id**: 工作区 ID
    - **document_id**: 文档 ID
    """
    try:
        report_service = ReportDocumentService(db)
        result = report_service.get_document_by_id(document_id)

        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=result["error"],
            )

        return ReportDocumentResponse(**result)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get report: {str(e)}"
        )


@router.post("/{workspace_id}/reports/generate-with-evidence")
async def generate_report_with_evidence(
    workspace_id: str,
    title: str = Query(..., description="报告标题"),
    requirements: str = Query(default="", description="报告要求"),
    source_ids: str = Query(default=None, description="限定知识源 ID，逗号分隔"),
    use_wiki: bool = Query(default=True, description="是否使用 Wiki 知识"),
    db: Session = Depends(get_db),
):
    """
    基于 RAG + Wiki 生成报告。

    - **workspace_id**: 工作区 ID
    - **title**: 报告标题
    - **requirements**: 报告要求
    - **source_ids**: 限定知识源 ID，逗号分隔
    - **use_wiki**: 是否使用 Wiki 知识
    """
    try:
        vector_store = get_vector_store()

        # 解析 source_ids
        source_id_list = None
        if source_ids:
            source_id_list = [s.strip() for s in source_ids.split(",") if s.strip()]

        service = ReportWorkflowService(db, vector_store)
        result = service.generate(
            workspace_id=workspace_id,
            title=title,
            requirements=requirements,
            source_ids=source_id_list,
            use_wiki=use_wiki,
        )

        if not result.get("success"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=result.get("error", "报告生成失败"),
            )

        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Report generation failed: {str(e)}"
        )
