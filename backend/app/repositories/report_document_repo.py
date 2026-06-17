"""
ReportDocument Repository

汇报文档数据库操作。
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.report_document import ReportDocument


class ReportDocumentRepository:
    """汇报文档仓库"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, document: ReportDocument | dict) -> ReportDocument:
        """创建汇报文档"""
        if isinstance(document, dict):
            document = ReportDocument(**document)
        self.db.add(document)
        self.db.flush()
        return document

    def get_by_id(self, document_id: str) -> Optional[ReportDocument]:
        """根据 ID 获取汇报文档"""
        return self.db.query(ReportDocument).filter(ReportDocument.id == document_id).first()

    def get_by_workspace(
        self,
        workspace_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> List[ReportDocument]:
        """获取工作区的汇报文档"""
        return (
            self.db.query(ReportDocument)
            .filter(ReportDocument.workspace_id == workspace_id)
            .order_by(ReportDocument.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

    def count_by_workspace(self, workspace_id: str) -> int:
        """统计工作区的汇报文档数"""
        return self.db.query(ReportDocument).filter(
            ReportDocument.workspace_id == workspace_id
        ).count()
