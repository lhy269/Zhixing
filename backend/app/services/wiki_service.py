"""Services for wiki-like knowledge consolidation."""

import uuid
from typing import Any, Dict, List
from sqlalchemy.orm import Session
from ..repositories.wiki_repo import WikiItemRepository, WikiPageRepository


class WikiRefreshService:
    """Persist structured wiki items with evidence back-links."""

    def __init__(self, db: Session):
        self.page_repo = WikiPageRepository(db)
        self.item_repo = WikiItemRepository(db)

    def upsert_page_items(
        self,
        workspace_id: str,
        page_type: str,
        page_title: str,
        items: List[Dict[str, Any]],
        evidence_pack: Dict[str, Any],
        page_summary: str = "",
    ) -> Dict[str, Any]:
        page = self._get_or_create_page(
            workspace_id=workspace_id,
            page_type=page_type,
            page_title=page_title,
            page_summary=page_summary,
        )
        evidence_by_id = {
            item["evidence_id"]: item
            for item in evidence_pack.get("items", [])
            if item.get("evidence_id")
        }

        saved_items = []
        for item in items:
            linked_evidence = [
                evidence_by_id[evidence_id]
                for evidence_id in item.get("evidence_ids", [])
                if evidence_id in evidence_by_id
            ]
            saved_items.append(
                self.item_repo.upsert_by_title(
                    {
                        "id": str(uuid.uuid4()),
                        "page_id": page.id,
                        "workspace_id": workspace_id,
                        "item_type": item["item_type"],
                        "title": item["title"],
                        "content_json": item.get("content", {}),
                        "source_ids_json": self._unique_values(link.get("source_id") for link in linked_evidence),
                        "chunk_ids_json": self._unique_values(link.get("chunk_id") for link in linked_evidence),
                        "confidence": item.get("confidence"),
                        "status": item.get("status", "active"),
                    }
                )
            )

        return {"page": page, "items": saved_items}

    def _get_or_create_page(
        self,
        workspace_id: str,
        page_type: str,
        page_title: str,
        page_summary: str,
    ):
        existing_pages = self.page_repo.get_by_workspace(
            workspace_id=workspace_id,
            page_type=page_type,
            status="active",
        )
        if existing_pages:
            return existing_pages[0]
        return self.page_repo.create(
            {
                "id": str(uuid.uuid4()),
                "workspace_id": workspace_id,
                "page_type": page_type,
                "title": page_title,
                "summary": page_summary,
                "status": "active",
                "metadata_json": {},
            }
        )

    def _unique_values(self, values) -> List[str]:
        unique = []
        for value in values:
            if value and value not in unique:
                unique.append(value)
        return unique
