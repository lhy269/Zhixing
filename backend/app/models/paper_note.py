"""
PaperNote 数据模型

基于论文原文 chunk 的、可追溯、有证据引用的结构化论文笔记。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON
from ..db.base import Base


class PaperNote(Base):
    """结构化论文笔记模型"""

    __tablename__ = "paper_notes"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 外键
    paper_id = Column(String(36), nullable=False, index=True)
    workspace_id = Column(String(36), nullable=False, index=True)

    # 结构化字段（JSON 格式，包含 summary, evidence_chunk_ids, confidence）
    problem_json = Column(JSON, nullable=True, comment="解决问题")
    method_json = Column(JSON, nullable=True, comment="核心方法")
    contribution_json = Column(JSON, nullable=True, comment="主要贡献")
    experiment_json = Column(JSON, nullable=True, comment="实验设置")
    results_json = Column(JSON, nullable=True, comment="主要结果")
    limitations_json = Column(JSON, nullable=True, comment="局限性")
    relevance_json = Column(JSON, nullable=True, comment="与工作区相关性")

    # 总结
    overall_summary = Column(Text, nullable=True, comment="整体总结")
    read_priority = Column(String(20), default="medium", comment="阅读优先级: high/medium/low")

    # 元数据
    source_chunk_ids = Column(JSON, default=list, comment="来源 chunk ID 列表")
    model_name = Column(String(100), nullable=True, comment="使用的模型")
    prompt_version = Column(String(50), nullable=True, comment="Prompt 版本")
    status = Column(String(20), default="pending", comment="状态: pending/generating/completed/failed")
    error_message = Column(Text, nullable=True, comment="错误信息")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment="更新时间")
    generated_at = Column(DateTime, nullable=True, comment="生成时间")

    def __repr__(self):
        return f"<PaperNote(id={self.id}, paper_id={self.paper_id}, status={self.status})>"
