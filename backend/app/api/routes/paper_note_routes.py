"""
PaperNote API Routes

论文笔记相关的 HTTP 接口。
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...services.paper_note_service import PaperNoteService
from ...schemas.paper_note_schema import (
    PaperNoteGenerateRequest,
    PaperNoteGenerateResponse,
    PaperNoteResponse,
    PaperNoteUpdateRequest,
)
from ...core.exceptions import NotFoundException

router = APIRouter(tags=["paper_notes"])


@router.post(
    "/api/papers/{paper_id}/structure",
    response_model=PaperNoteGenerateResponse,
)
def generate_note(
    paper_id: str,
    request: PaperNoteGenerateRequest = None,
    db: Session = Depends(get_db),
):
    """
    生成结构化笔记

    - **paper_id**: 论文 ID
    - **regenerate**: 是否重新生成
    - **workspace_goal**: 工作区目标
    """
    if request is None:
        request = PaperNoteGenerateRequest()

    service = PaperNoteService(db)
    try:
        result = service.generate_note(
            paper_id=paper_id,
            workspace_goal=request.workspace_goal,
            regenerate=request.regenerate,
        )

        if not result.get("success"):
            error_type = result.get("error_type", "unknown_error")
            if error_type == "paper_not_indexed":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=result.get("message"),
                )
            elif error_type == "paper_note_validation_failed":
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=result.get("message"),
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=result.get("message", "Unknown error"),
                )

        return PaperNoteGenerateResponse(**result)

    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)


@router.get(
    "/api/papers/{paper_id}/notes",
    response_model=list,
)
def get_notes(
    paper_id: str,
    db: Session = Depends(get_db),
):
    """
    获取论文笔记

    - **paper_id**: 论文 ID
    """
    service = PaperNoteService(db)
    try:
        notes = service.get_notes(paper_id)
        return notes
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)


@router.patch(
    "/api/notes/{note_id}",
    response_model=PaperNoteResponse,
)
def update_note(
    note_id: str,
    request: PaperNoteUpdateRequest,
    db: Session = Depends(get_db),
):
    """
    更新笔记

    - **note_id**: 笔记 ID
    """
    service = PaperNoteService(db)
    try:
        update_data = request.model_dump(exclude_unset=True)
        note = service.update_note(note_id, update_data)
        return note
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)


@router.delete(
    "/api/notes/{note_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_note(
    note_id: str,
    db: Session = Depends(get_db),
):
    """
    删除笔记

    - **note_id**: 笔记 ID
    """
    service = PaperNoteService(db)
    try:
        service.delete_note(note_id)
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)
