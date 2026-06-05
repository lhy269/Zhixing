"""
数据库初始化脚本

创建所有表。
"""

import os
import sys

# 添加项目路径
backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, backend_dir)

from app.db.base import Base
from app.db.session import engine
from app.models import Workspace, Paper, PaperChunk, PaperNote, AgentRun, ToolCall


def init_db():
    """创建所有表"""
    print("Creating tables...")
    Base.metadata.create_all(bind=engine)
    print("Tables created successfully!")


if __name__ == "__main__":
    init_db()
