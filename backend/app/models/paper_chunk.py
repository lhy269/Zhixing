"""
PaperChunk 数据模型

保存论文文本片段的元信息。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, Integer, ForeignKey
from ..db.base import Base


class PaperChunk(Base):
    """论文文本片段模型"""

    __tablename__ = "paper_chunks"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 外键
    paper_id = Column(String(36), ForeignKey("papers.id"), nullable=False, index=True)
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False, index=True)

    # 片段信息
    chunk_index = Column(Integer, nullable=False, comment="片段序号")
    section_title = Column(String(200), nullable=True, comment="章节标题")
    page_start = Column(Integer, nullable=True, comment="起始页码")
    page_end = Column(Integer, nullable=True, comment="结束页码")
    text = Column(Text, nullable=False, comment="片段文本")
    token_count = Column(Integer, nullable=True, comment="token 数量")

    # ChromaDB 信息
    chroma_collection = Column(String(100), nullable=True, comment="ChromaDB 集合名")
    chroma_document_id = Column(String(100), nullable=True, comment="ChromaDB 文档 ID")
    embedding_model = Column(String(100), nullable=True, comment="Embedding 模型")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment="更新时间")

    def __repr__(self):
        return f"<PaperChunk(id={self.id}, paper_id={self.paper_id}, index={self.chunk_index})>"
