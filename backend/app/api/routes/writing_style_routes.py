"""
Writing style API routes.
"""

import os
import uuid
import shutil

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from ...core.config import settings
from ...db.session import get_db
from ...services.writing_style_service import WritingStyleService
from ...tools.document.document_to_markdown import document_to_markdown_tool

router = APIRouter(prefix="/api/workspaces", tags=["writing-style"])


@router.post("/{workspace_id}/writing-style/samples")
async def upload_writing_sample(
    workspace_id: str,
    file: UploadFile = File(..., description="写作样例文档"),
    db: Session = Depends(get_db),
):
    suffix = os.path.splitext(file.filename)[1].lower()
    if suffix not in {".docx", ".pdf", ".md", ".txt"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="只支持 .docx、.pdf、.md、.txt 写作样例",
        )

    sample_dir = os.path.join(settings.UPLOAD_DIR, "writing_samples")
    os.makedirs(sample_dir, exist_ok=True)
    file_path = os.path.join(sample_dir, f"{uuid.uuid4()}{suffix}")

    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        markdown_result = document_to_markdown_tool.execute(file_path=file_path)
        if not markdown_result.success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=markdown_result.error,
            )

        service = WritingStyleService(db)
        return service.analyze(
            workspace_id=workspace_id,
            markdown=markdown_result.data["markdown"],
            source_name=file.filename,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"写作风格分析失败: {str(exc)}",
        )


@router.get("/{workspace_id}/writing-style")
async def get_writing_style(
    workspace_id: str,
    db: Session = Depends(get_db),
):
    service = WritingStyleService(db)
    profile = service.get_latest(workspace_id)
    return {
        "success": True,
        "profile": profile,
    }
