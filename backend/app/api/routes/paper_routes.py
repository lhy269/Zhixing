"""
Paper API Routes

HTTP 接口，只处理请求和响应。
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...services.paper_service import PaperService
from ...schemas.paper_schema import (
    PaperCreate,
    PaperUpdate,
    PaperResponse,
    PaperListResponse,
    PaperUploadResponse,
)
from ...core.exceptions import NotFoundException

router = APIRouter(tags=["papers"])


@router.post(
    "/api/papers/upload",
    response_model=PaperUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_pdf_default(
    file: UploadFile = File(..., description="PDF 文件"),
    db: Session = Depends(get_db),
):
    """
    上传 PDF 并自动解析元数据（使用默认工作区）

    - **file**: PDF 文件
    """
    # 验证文件类型
    if not file.filename.endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are allowed"
        )

    service = PaperService(db)
    try:
        content = await file.read()
        return service.upload_pdf("default", content, file.filename)
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)


@router.post(
    "/api/workspaces/{workspace_id}/papers/upload",
    response_model=PaperUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_pdf(
    workspace_id: str,
    file: UploadFile = File(..., description="PDF 文件"),
    db: Session = Depends(get_db),
):
    """
    上传 PDF 并自动解析元数据（指定工作区）

    - **workspace_id**: 工作区 ID
    - **file**: PDF 文件
    """
    # 验证文件类型
    if not file.filename.endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are allowed"
        )

    service = PaperService(db)
    try:
        content = await file.read()
        return service.upload_pdf(workspace_id, content, file.filename)
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)


@router.post(
    "/api/workspaces/{workspace_id}/papers",
    response_model=PaperResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_paper(
    workspace_id: str,
    data: PaperCreate,
    db: Session = Depends(get_db),
):
    """
    保存论文元数据

    - **workspace_id**: 工作区 ID
    - **title**: 论文标题（必填）
    - **authors**: 作者列表
    - **published_date**: 发布日期
    - **source**: 来源
    - **abstract**: 摘要
    - **url**: 论文链接
    - **pdf_path**: 本地 PDF 路径
    - **doi**: DOI
    - **citation_count**: 引用数量
    - **tags**: 标签列表
    - **is_selected**: 是否标记为重点文献
    - **relevance**: 与当前工作区的相关性说明
    """
    service = PaperService(db)
    try:
        return service.create_paper(workspace_id, data)
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)


@router.get(
    "/api/workspaces/{workspace_id}/papers",
    response_model=PaperListResponse,
)
def list_papers(
    workspace_id: str,
    skip: int = Query(0, ge=0, description="跳过数量"),
    limit: int = Query(100, ge=1, le=1000, description="限制数量"),
    db: Session = Depends(get_db),
):
    """
    查询某个工作区下的文献列表

    - **workspace_id**: 工作区 ID
    - **skip**: 跳过数量
    - **limit**: 限制数量
    """
    service = PaperService(db)
    try:
        return service.list_papers(workspace_id, skip, limit)
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)


@router.get(
    "/api/papers/{paper_id}",
    response_model=PaperResponse,
)
def get_paper(
    paper_id: str,
    db: Session = Depends(get_db),
):
    """
    查看单篇论文详情

    - **paper_id**: 论文 ID
    """
    service = PaperService(db)
    try:
        return service.get_paper(paper_id)
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)


@router.patch(
    "/api/papers/{paper_id}",
    response_model=PaperResponse,
)
def update_paper(
    paper_id: str,
    data: PaperUpdate,
    db: Session = Depends(get_db),
):
    """
    更新论文信息

    - **paper_id**: 论文 ID
    - **title**: 论文标题
    - **authors**: 作者列表
    - **published_date**: 发布日期
    - **source**: 来源
    - **abstract**: 摘要
    - **url**: 论文链接
    - **pdf_path**: 本地 PDF 路径
    - **doi**: DOI
    - **citation_count**: 引用数量
    - **tags**: 标签列表
    - **is_selected**: 是否标记为重点文献
    - **relevance**: 与当前工作区的相关性说明
    """
    service = PaperService(db)
    try:
        return service.update_paper(paper_id, data)
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)


@router.delete(
    "/api/papers/{paper_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_paper(
    paper_id: str,
    db: Session = Depends(get_db),
):
    """
    删除论文

    - **paper_id**: 论文 ID
    """
    service = PaperService(db)
    try:
        service.delete_paper(paper_id)
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)
