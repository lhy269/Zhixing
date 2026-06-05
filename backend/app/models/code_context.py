"""
CodeContext 数据模型

保存代码上下文。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON
from ..db.base import Base


class CodeContext(Base):
    """代码上下文"""

    __tablename__ = "code_contexts"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 关联
    workspace_id = Column(String(36), nullable=False, index=True)

    # 代码上下文信息
    title = Column(String(200), nullable=False, comment="上下文标题")
    directory_tree = Column(Text, comment="目录树")
    key_files = Column(JSON, comment="关键文件内容")
    description = Column(Text, comment="用户描述")

    # 分析结果
    analysis_result = Column(JSON, comment="分析结果")

    # 元数据
    model_name = Column(String(100), comment="使用的模型")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment="更新时间")

    def __repr__(self):
        return f"<CodeContext(id={self.id}, title={self.title})>"
