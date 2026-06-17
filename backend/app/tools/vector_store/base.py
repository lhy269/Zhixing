"""Thin vector store contract used by RAG services."""

from typing import Any, Dict, List, Protocol


class VectorStore(Protocol):
    """Minimal interface shared by test and production vector stores."""

    def health_check(self) -> Dict[str, Any]:
        ...

    def upsert_chunks(self, collection_name: str, points: List[Dict[str, Any]]) -> Dict[str, Any]:
        ...

    def search(
        self,
        collection_name: str,
        query_vector: List[float],
        filters: Dict[str, Any],
        top_k: int,
    ) -> List[Dict[str, Any]]:
        ...

    def mark_inactive_by_source_version(
        self,
        collection_name: str,
        source_id: str,
        version_id: str,
    ) -> Dict[str, Any]:
        ...

