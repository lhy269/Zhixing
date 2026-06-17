"""Repositories for KnowledgeSource and KnowledgeSourceVersion."""

from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.knowledge_source import KnowledgeSource
from ..models.knowledge_source_version import KnowledgeSourceVersion


class KnowledgeSourceRepository:
    """Database operations for generic knowledge sources."""

    def __init__(self, db: Session):
        self.db = db

    def create(self, data: dict) -> KnowledgeSource:
        source = KnowledgeSource(**data)
        self.db.add(source)
        self.db.commit()
        self.db.refresh(source)
        return source

    def get_by_id(self, source_id: str) -> Optional[KnowledgeSource]:
        return self.db.query(KnowledgeSource).filter(KnowledgeSource.id == source_id).first()

    def get_by_workspace(
        self,
        workspace_id: str,
        source_type: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[KnowledgeSource]:
        query = self.db.query(KnowledgeSource).filter(KnowledgeSource.workspace_id == workspace_id)
        if source_type:
            query = query.filter(KnowledgeSource.type == source_type)
        if status:
            query = query.filter(KnowledgeSource.status == status)
        return query.order_by(KnowledgeSource.created_at.desc()).all()

    def update_status(self, source_id: str, status: str) -> Optional[KnowledgeSource]:
        source = self.get_by_id(source_id)
        if not source:
            return None
        source.status = status
        self.db.commit()
        self.db.refresh(source)
        return source

    def set_current_version(
        self,
        source_id: str,
        version_id: str,
        status: Optional[str] = None,
    ) -> Optional[KnowledgeSource]:
        source = self.get_by_id(source_id)
        if not source:
            return None
        source.current_version_id = version_id
        if status:
            source.status = status
        self.db.commit()
        self.db.refresh(source)
        return source


class KnowledgeSourceVersionRepository:
    """Database operations for source versions."""

    def __init__(self, db: Session):
        self.db = db

    def create(self, data: dict) -> KnowledgeSourceVersion:
        version = KnowledgeSourceVersion(**data)
        self.db.add(version)
        self.db.commit()
        self.db.refresh(version)
        return version

    def get_by_id(self, version_id: str) -> Optional[KnowledgeSourceVersion]:
        return (
            self.db.query(KnowledgeSourceVersion)
            .filter(KnowledgeSourceVersion.id == version_id)
            .first()
        )

    def get_active_by_source(self, source_id: str) -> Optional[KnowledgeSourceVersion]:
        return (
            self.db.query(KnowledgeSourceVersion)
            .filter(
                KnowledgeSourceVersion.source_id == source_id,
                KnowledgeSourceVersion.is_active.is_(True),
            )
            .order_by(KnowledgeSourceVersion.created_at.desc())
            .first()
        )

    def get_by_source(self, source_id: str) -> List[KnowledgeSourceVersion]:
        return (
            self.db.query(KnowledgeSourceVersion)
            .filter(KnowledgeSourceVersion.source_id == source_id)
            .order_by(KnowledgeSourceVersion.created_at.desc())
            .all()
        )

    def mark_inactive_by_source(self, source_id: str) -> int:
        versions = (
            self.db.query(KnowledgeSourceVersion)
            .filter(
                KnowledgeSourceVersion.source_id == source_id,
                KnowledgeSourceVersion.is_active.is_(True),
            )
            .all()
        )
        for version in versions:
            version.is_active = False
        self.db.commit()
        return len(versions)

    def update_index_status(
        self,
        version_id: str,
        index_status: str,
        error_message: Optional[str] = None,
    ) -> Optional[KnowledgeSourceVersion]:
        version = self.get_by_id(version_id)
        if not version:
            return None
        version.index_status = index_status
        version.error_message = error_message
        self.db.commit()
        self.db.refresh(version)
        return version
