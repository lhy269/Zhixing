"""
知行工作台数据库模型基类

定义所有 SQLAlchemy 模型的基类。
"""

from sqlalchemy.ext.declarative import declarative_base

# 创建模型基类
Base = declarative_base()
