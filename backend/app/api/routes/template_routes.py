"""
ReportTemplate API Routes

汇报模板相关的 HTTP 接口。
"""

import os
import uuid
import shutil
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...services.report_template_service import ReportTemplateService
from ...schemas.report_template_schema import (
    ReportTemplateResponse,
    ReportTemplateListResponse,
)
from ...core.config import settings

router = APIRouter(prefix="/api/workspaces", tags=["templates"])


@router.post("/{workspace_id}/templates", response_model=ReportTemplateResponse)
async def upload_template(
    workspace_id: str,
    name: str = Query(..., description="模板名称"),
    file: UploadFile = File(..., description="Word 模板文件"),
    db: Session = Depends(get_db),
):
    """
    上传 Word 模板

    - **workspace_id**: 工作区 ID
    - **name**: 模板名称
    - **file**: Word 模板文件 (.docx)
    """
    try:
        # 1. 检查文件类型
        if not file.filename.endswith('.docx'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="只支持 .docx 格式的文件",
            )

        # 2. 保存文件
        template_dir = os.path.join(settings.UPLOAD_DIR, "templates")
        os.makedirs(template_dir, exist_ok=True)

        file_id = str(uuid.uuid4())
        file_path = os.path.join(template_dir, f"{file_id}.docx")

        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # 3. 解析模板
        template_service = ReportTemplateService(db)
        result = template_service.upload_and_parse(
            workspace_id=workspace_id,
            name=name,
            file_path=file_path,
        )

        if not result["success"]:
            # 删除已上传的文件
            if os.path.exists(file_path):
                os.remove(file_path)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=result["error"],
            )

        return ReportTemplateResponse(**result)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Template upload failed: {str(e)}"
        )


@router.get("/{workspace_id}/templates", response_model=ReportTemplateListResponse)
async def list_templates(
    workspace_id: str,
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    db: Session = Depends(get_db),
):
    """
    获取工作区的模板列表

    - **workspace_id**: 工作区 ID
    - **page**: 页码（默认 1）
    - **page_size**: 每页数量（默认 20）
    """
    try:
        template_service = ReportTemplateService(db)
        result = template_service.get_templates(
            workspace_id=workspace_id,
            page=page,
            page_size=page_size,
        )

        return ReportTemplateListResponse(**result)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list templates: {str(e)}"
        )


@router.get("/{workspace_id}/templates/{template_id}", response_model=ReportTemplateResponse)
async def get_template(
    workspace_id: str,
    template_id: str,
    db: Session = Depends(get_db),
):
    """
    获取模板详情

    - **workspace_id**: 工作区 ID
    - **template_id**: 模板 ID
    """
    try:
        template_service = ReportTemplateService(db)
        result = template_service.get_template_by_id(template_id)

        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=result["error"],
            )

        return ReportTemplateResponse(**result)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get template: {str(e)}"
        )
