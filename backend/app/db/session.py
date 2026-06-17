"""
知行工作台数据库会话管理模块

配置 SQLAlchemy 数据库连接和会话管理。
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.ext.declarative import declarative_base
from ..core.config import settings


def _engine_kwargs(database_url: str) -> dict:
    """按数据库类型生成 SQLAlchemy engine 参数。"""
    kwargs = {"echo": settings.DEBUG, "pool_pre_ping": True}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return kwargs


# 创建数据库引擎，兼容 SQLite / PostgreSQL / MySQL
engine = create_engine(settings.DATABASE_URL, **_engine_kwargs(settings.DATABASE_URL))

# 创建会话工厂
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def get_db():
    """
    获取数据库会话（用于 FastAPI 依赖注入）

    Yields:
        Session: 数据库会话
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
