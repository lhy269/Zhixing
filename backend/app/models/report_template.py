"""
ReportTemplate 数据模型

保存 Word 模板信息。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON
from ..db.base import Base


class ReportTemplate(Base):
    """汇报模板"""

    __tablename__ = "report_templates"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 关联
    workspace_id = Column(String(36), nullable=False, index=True)

    # 模板信息
    name = Column(String(200), nullable=False, comment="模板名称")
    file_path = Column(String(500), nullable=False, comment="文件路径")
    headings = Column(JSON, comment="标题结构")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")

    def __repr__(self):
        return f"<ReportTemplate(id={self.id}, name={self.name})>"
