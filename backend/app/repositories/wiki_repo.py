"""Repositories for wiki-like generated knowledge pages."""

from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.wiki_item import WikiItem
from ..models.wiki_page import WikiPage


class WikiPageRepository:
    """Database operations for wiki-like pages."""

    def __init__(self, db: Session):
        self.db = db

    def create(self, data: dict) -> WikiPage:
        page = WikiPage(**data)
        self.db.add(page)
        self.db.commit()
        self.db.refresh(page)
        return page

    def get_by_id(self, page_id: str) -> Optional[WikiPage]:
        return self.db.query(WikiPage).filter(WikiPage.id == page_id).first()

    def get_by_workspace(
        self,
        workspace_id: str,
        page_type: Optional[str] = None,
        status: Optional[str] = "active",
    ) -> List[WikiPage]:
        query = self.db.query(WikiPage).filter(WikiPage.workspace_id == workspace_id)
        if page_type:
            query = query.filter(WikiPage.page_type == page_type)
        if status:
            query = query.filter(WikiPage.status == status)
        return query.order_by(WikiPage.updated_at.desc()).all()


class WikiItemRepository:
    """Database operations for structured wiki items."""

    def __init__(self, db: Session):
        self.db = db

    def upsert_by_title(self, data: dict) -> WikiItem:
        item = (
            self.db.query(WikiItem)
            .filter(
                WikiItem.page_id == data["page_id"],
                WikiItem.item_type == data["item_type"],
                WikiItem.title == data["title"],
            )
            .first()
        )
        if not item:
            item = WikiItem(**data)
            self.db.add(item)
        else:
            for key, value in data.items():
                if key != "id" and hasattr(item, key):
                    setattr(item, key, value)
        self.db.commit()
        self.db.refresh(item)
        return item

    def get_by_page(self, page_id: str, status: Optional[str] = "active") -> List[WikiItem]:
        query = self.db.query(WikiItem).filter(WikiItem.page_id == page_id)
        if status:
            query = query.filter(WikiItem.status == status)
        return query.order_by(WikiItem.updated_at.desc()).all()

    def get_by_workspace(
        self,
        workspace_id: str,
        item_type: Optional[str] = None,
        status: Optional[str] = "active",
    ) -> List[WikiItem]:
        query = self.db.query(WikiItem).filter(WikiItem.workspace_id == workspace_id)
        if item_type:
            query = query.filter(WikiItem.item_type == item_type)
        if status:
            query = query.filter(WikiItem.status == status)
        return query.order_by(WikiItem.updated_at.desc()).all()

    def find_by_chunk_id(self, workspace_id: str, chunk_id: str) -> List[WikiItem]:
        items = self.get_by_workspace(workspace_id=workspace_id, status="active")
        return [item for item in items if chunk_id in (item.chunk_ids_json or [])]
