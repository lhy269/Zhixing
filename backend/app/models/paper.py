"""
Paper 数据模型

保存文献元数据。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON, Integer, Boolean, ForeignKey
from ..db.base import Base


class Paper(Base):
    """论文模型"""

    __tablename__ = "papers"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 外键
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False, index=True)

    # 基本信息
    title = Column(String(500), nullable=False, comment="论文标题")
    authors = Column(JSON, default=list, comment="作者列表")
    published_date = Column(String(50), nullable=True, comment="发布日期")
    source = Column(String(50), nullable=True, comment="来源: local_pdf/arxiv/semantic_scholar/crossref")

    # 内容
    abstract = Column(Text, nullable=True, comment="摘要")
    url = Column(String(500), nullable=True, comment="论文链接")
    pdf_path = Column(String(500), nullable=True, comment="本地 PDF 路径")
    doi = Column(String(100), nullable=True, comment="DOI")

    # 统计
    citation_count = Column(Integer, default=0, comment="引用数量")

    # 标记
    tags = Column(JSON, default=list, comment="标签列表")
    is_selected = Column(Boolean, default=False, comment="是否标记为重点文献")

    # 相关性
    relevance = Column(Text, nullable=True, comment="与当前工作区的相关性说明")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment="更新时间")

    def __repr__(self):
        return f"<Paper(id={self.id}, title={self.title[:30]}...)>"
