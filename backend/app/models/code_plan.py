"""
CodePlan 数据模型

保存代码规划结果。
"""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON
from ..db.base import Base


class CodePlan(Base):
    """代码规划"""

    __tablename__ = "code_plans"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 关联
    workspace_id = Column(String(36), nullable=False, index=True)
    task_plan_id = Column(String(36), nullable=True, index=True)
    code_context_id = Column(String(36), nullable=True, index=True)

    # 代码规划信息
    title = Column(String(200), nullable=False, comment="规划标题")
    description = Column(Text, comment="规划描述")
    file_suggestions = Column(JSON, comment="文件级修改建议")
    implementation_steps = Column(JSON, comment="实现步骤")

    # 提示词
    claude_code_prompt = Column(Text, comment="Claude Code 提示词")
    cursor_prompt = Column(Text, comment="Cursor 提示词")

    # 元数据
    model_name = Column(String(100), comment="使用的模型")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")

    def __repr__(self):
        return f"<CodePlan(id={self.id}, title={self.title})>"
