"""
ProjectAlignment 数据模型

保存项目状态对齐结果。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON
from ..db.base import Base


class ProjectAlignment(Base):
    """项目状态对齐"""

    __tablename__ = "project_alignments"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 关联
    workspace_id = Column(String(36), nullable=False, index=True)

    # 对齐结果
    reference_points = Column(JSON, comment="可借鉴点")
    non_applicable = Column(JSON, comment="不适合点")
    extension_directions = Column(JSON, comment="扩展方向")
    risks = Column(JSON, comment="风险")
    priorities = Column(JSON, comment="优先级")
    overall_summary = Column(Text, comment="总体摘要")

    # 元数据
    model_name = Column(String(100), comment="使用的模型")
    paper_count = Column(JSON, comment="分析的论文数量")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")

    def __repr__(self):
        return f"<ProjectAlignment(id={self.id}, workspace_id={self.workspace_id})>"
