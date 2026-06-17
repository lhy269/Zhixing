from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.db.base import Base
from backend.app.models.workspace import Workspace
from backend.app.services.wiki_service import WikiRefreshService


def make_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id="default", name="默认工作区"))
    session.commit()
    return session


def test_wiki_refresh_service_upserts_structured_items_with_evidence():
    db = make_db()
    service = WikiRefreshService(db)
    evidence_pack = {
        "items": [
            {
                "evidence_id": "E1",
                "source_id": "source-1",
                "chunk_id": "chunk-1",
                "text": "数据标注存在延期风险。",
            }
        ]
    }

    page = service.upsert_page_items(
        workspace_id="default",
        page_type="risk_register",
        page_title="风险台账",
        items=[
            {
                "item_type": "risk",
                "title": "数据标注延期",
                "content": {"risk": "数据标注存在延期风险", "status": "open"},
                "evidence_ids": ["E1"],
                "confidence": 0.8,
            }
        ],
        evidence_pack=evidence_pack,
    )

    assert page["page"].page_type == "risk_register"
    assert page["items"][0].title == "数据标注延期"
    assert page["items"][0].source_ids_json == ["source-1"]
    assert page["items"][0].chunk_ids_json == ["chunk-1"]
