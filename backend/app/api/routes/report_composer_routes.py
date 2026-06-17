"""
Report Composer Routes

汇报生成 API 路由。
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...db.session import get_db
from ...core.vector_store_factory import get_vector_store
from ...schemas.report_composer_schema import (
    ReportComposeRequest,
    ReportComposeResponse,
)
from ...services.report_composer_service import ReportComposerService

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/workspaces/{workspace_id}/report-composer",
    tags=["report-composer"],
)


@router.post("/compose", response_model=ReportComposeResponse)
def compose_report(
    workspace_id: str,
    request: ReportComposeRequest,
    db: Session = Depends(get_db),
):
    """
    生成汇报。

    支持三种模式：
    - material: 只有材料，生成材料阅读汇报
    - work_notes: 只有工作描述，生成工作周报
    - fusion: 材料 + 工作描述，生成融合汇报
    - auto: 自动判断（默认）

    如果 source_ids 不为空，调用 RAG 获取 evidence_pack。
    如果 work_notes 不为空，调用 LLM 将工作描述专业化。
    """
    # 验证输入
    if not request.source_ids and not request.work_notes:
        raise HTTPException(
            status_code=400,
            detail="必须提供 source_ids 或 work_notes 之一"
        )

    vector_store = get_vector_store()
    service = ReportComposerService(db, vector_store)

    try:
        result = service.compose(
            workspace_id=workspace_id,
            title=request.title,
            report_type=request.report_type,
            source_ids=request.source_ids,
            work_notes=request.work_notes,
            requirements=request.requirements,
        )

        if not result.get("success"):
            raise HTTPException(
                status_code=400,
                detail=result.get("error", "汇报生成失败"),
            )

        return ReportComposeResponse(
            success=result["success"],
            agent_run_id=result.get("agent_run_id"),
            document_id=result.get("document_id"),
            title=result.get("title", ""),
            content=result.get("content", ""),
            report_type=result.get("report_type", ""),
            citation_map=result.get("citation_map", {}),
            evidence_pack=result.get("evidence_pack", {}),
            work_summary=result.get("work_summary", ""),
            critic_result=result.get("critic_result", {}),
            document_saved=result.get("document_saved", False),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"汇报生成失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))
