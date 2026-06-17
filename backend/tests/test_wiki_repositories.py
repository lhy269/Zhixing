from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.db.base import Base
from backend.app.models.workspace import Workspace
from backend.app.repositories.wiki_repo import WikiItemRepository, WikiPageRepository


def make_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id="default", name="默认工作区"))
    session.commit()
    return session


def test_wiki_repositories_create_pages_upsert_items_and_find_by_chunk():
    db = make_db()
    page_repo = WikiPageRepository(db)
    item_repo = WikiItemRepository(db)

    page = page_repo.create(
        {
            "id": "page-1",
            "workspace_id": "default",
            "page_type": "risk_register",
            "title": "风险台账",
            "summary": "项目风险汇总",
            "status": "active",
            "metadata_json": {},
        }
    )

    item = item_repo.upsert_by_title(
        {
            "id": "item-1",
            "page_id": page.id,
            "workspace_id": "default",
            "item_type": "risk",
            "title": "数据标注滞后",
            "content_json": {"status": "open"},
            "source_ids_json": ["source-1"],
            "chunk_ids_json": ["chunk-1"],
            "confidence": 0.8,
            "status": "active",
        }
    )
    updated = item_repo.upsert_by_title(
        {
            "id": "item-2",
            "page_id": page.id,
            "workspace_id": "default",
            "item_type": "risk",
            "title": "数据标注滞后",
            "content_json": {"status": "mitigating"},
            "source_ids_json": ["source-1"],
            "chunk_ids_json": ["chunk-1", "chunk-2"],
            "confidence": 0.9,
            "status": "active",
        }
    )

    pages = page_repo.get_by_workspace("default")
    items = item_repo.get_by_page(page.id)
    linked = item_repo.find_by_chunk_id("default", "chunk-2")

    assert pages[0].title == "风险台账"
    assert item.id == updated.id
    assert len(items) == 1
    assert items[0].content_json["status"] == "mitigating"
    assert linked[0].title == "数据标注滞后"
