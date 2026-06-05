"""
ReportTemplate Repository

汇报模板数据库操作。
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.report_template import ReportTemplate


class ReportTemplateRepository:
    """汇报模板仓库"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, template: ReportTemplate) -> ReportTemplate:
        """创建汇报模板"""
        self.db.add(template)
        self.db.flush()
        return template

    def get_by_id(self, template_id: str) -> Optional[ReportTemplate]:
        """根据 ID 获取汇报模板"""
        return self.db.query(ReportTemplate).filter(ReportTemplate.id == template_id).first()

    def get_by_workspace(
        self,
        workspace_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> List[ReportTemplate]:
        """获取工作区的汇报模板"""
        return (
            self.db.query(ReportTemplate)
            .filter(ReportTemplate.workspace_id == workspace_id)
            .order_by(ReportTemplate.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

    def count_by_workspace(self, workspace_id: str) -> int:
        """统计工作区的汇报模板数"""
        return self.db.query(ReportTemplate).filter(
            ReportTemplate.workspace_id == workspace_id
        ).count()
