"""Repository for vector point lifecycle records."""

from typing import List
from sqlalchemy.orm import Session
from ..models.vector_index_record import VectorIndexRecord


class VectorIndexRecordRepository:
    """Database operations for vector index records."""

    def __init__(self, db: Session):
        self.db = db

    def create_batch(self, records_data: List[dict]) -> List[VectorIndexRecord]:
        records = [VectorIndexRecord(**data) for data in records_data]
        self.db.add_all(records)
        self.db.commit()
        return records

    def get_by_version(self, version_id: str) -> List[VectorIndexRecord]:
        return (
            self.db.query(VectorIndexRecord)
            .filter(VectorIndexRecord.version_id == version_id)
            .order_by(VectorIndexRecord.created_at.asc())
            .all()
        )

    def get_by_source(self, source_id: str) -> List[VectorIndexRecord]:
        return (
            self.db.query(VectorIndexRecord)
            .filter(VectorIndexRecord.source_id == source_id)
            .order_by(VectorIndexRecord.created_at.asc())
            .all()
        )

    def mark_stale_by_version(self, version_id: str) -> int:
        records = self.get_by_version(version_id)
        for record in records:
            record.status = "stale"
        self.db.commit()
        return len(records)

    def mark_stale_by_source(self, source_id: str) -> int:
        records = self.get_by_source(source_id)
        for record in records:
            record.status = "stale"
        self.db.commit()
        return len(records)
