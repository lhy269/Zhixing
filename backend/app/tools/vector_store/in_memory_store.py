"""In-memory vector store for contract tests and service-level unit tests."""

import math
from typing import Any, Dict, List


class InMemoryVectorStore:
    """Small deterministic vector store with payload filtering."""

    def __init__(self):
        self.collections: Dict[str, Dict[str, Dict[str, Any]]] = {}

    def health_check(self) -> Dict[str, Any]:
        return {"ok": True, "backend": "in_memory"}

    def upsert_chunks(self, collection_name: str, points: List[Dict[str, Any]]) -> Dict[str, Any]:
        collection = self.collections.setdefault(collection_name, {})
        for point in points:
            collection[point["point_id"]] = point
        return {"upserted": len(points)}

    def search(
        self,
        collection_name: str,
        query_vector: List[float],
        filters: Dict[str, Any],
        top_k: int,
    ) -> List[Dict[str, Any]]:
        collection = self.collections.get(collection_name, {})
        matches = []
        for point in collection.values():
            payload = point.get("payload", {})
            if not self._matches_filters(payload, filters):
                continue
            matches.append({**point, "score": self._cosine(query_vector, point["vector"])})

        matches.sort(key=lambda item: item["score"], reverse=True)
        return matches[:top_k]

    def mark_inactive_by_source_version(
        self,
        collection_name: str,
        source_id: str,
        version_id: str,
    ) -> Dict[str, Any]:
        updated = 0
        for point in self.collections.get(collection_name, {}).values():
            payload = point.get("payload", {})
            if payload.get("source_id") == source_id and payload.get("version_id") == version_id:
                payload["is_active"] = False
                updated += 1
        return {"updated": updated}

    def _matches_filters(self, payload: Dict[str, Any], filters: Dict[str, Any]) -> bool:
        for key, expected in filters.items():
            if expected is None:
                continue
            actual = payload.get(key)
            if isinstance(expected, list):
                if actual not in expected:
                    return False
            elif actual != expected:
                return False
        return True

    def _cosine(self, left: List[float], right: List[float]) -> float:
        dot = sum(a * b for a, b in zip(left, right))
        left_norm = math.sqrt(sum(a * a for a in left))
        right_norm = math.sqrt(sum(b * b for b in right))
        if left_norm == 0 or right_norm == 0:
            return 0.0
        return dot / (left_norm * right_norm)

