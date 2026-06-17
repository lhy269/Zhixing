"""
共享的测试配置和 fixture。
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace


def make_db():
    """
    创建内存数据库会话。

    使用 SQLite 内存数据库，每次调用创建新的数据库。
    自动创建所有表和默认工作区。
    """
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id="default", name="默认工作区"))
    session.commit()
    return session


@pytest.fixture
def db():
    """数据库会话 fixture。"""
    session = make_db()
    yield session
    session.close()


@pytest.fixture
def vector_store():
    """InMemoryVectorStore fixture。"""
    from app.tools.vector_store.in_memory_store import InMemoryVectorStore
    return InMemoryVectorStore()
