"""
ReportDocument 数据模型

保存汇报文档。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON
from ..db.base import Base


class ReportDocument(Base):
    """汇报文档"""

    __tablename__ = "report_documents"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 关联
    workspace_id = Column(String(36), nullable=False, index=True)
    template_id = Column(String(36), nullable=True, index=True)

    # 文档信息
    title = Column(String(200), nullable=False, comment="文档标题")
    content = Column(JSON, comment="分章节内容")
    file_path = Column(String(500), nullable=True, comment="导出的 docx 路径")

    # 元数据
    model_name = Column(String(100), comment="使用的模型")
    paper_count = Column(JSON, comment="引用的论文数量")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")

    def __repr__(self):
        return f"<ReportDocument(id={self.id}, title={self.title})>"
