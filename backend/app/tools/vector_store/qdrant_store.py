"""
Qdrant-backed Vector Store

使用 qdrant-client 本地模式（文件持久化），不依赖外部服务。
实现 VectorStore Protocol，替换 ChromaDB。
"""

import hashlib
import logging
import os
import uuid
from typing import Any, Dict, List, Optional

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue,
    MatchAny, PointIdsList,
)

from ...core.config import settings

logger = logging.getLogger(__name__)

DEFAULT_COLLECTION = "knowledge_chunks"
DEFAULT_VECTOR_SIZE = 2560


def _model_slug() -> str:
    model = settings.EMBEDDING_MODEL
    return model.replace("-", "_").replace(":", "_")[:40]


def _physical_name(logical: str, model: str, dim: int) -> str:
    return f"{logical}__{model}__{dim}"


def _to_uuid(point_id: str) -> str:
    """将任意 point_id 转换为 UUID 格式。"""
    h = hashlib.md5(point_id.encode()).hexdigest()
    return str(uuid.UUID(hex=h))


class QdrantVectorStore:
    """Qdrant-backed vector store. Local mode, no server needed."""

    def __init__(self, storage_dir: Optional[str] = None):
        self._storage_dir = storage_dir or os.path.join(settings.STORAGE_DIR or "./storage", "qdrant")
        os.makedirs(self._storage_dir, exist_ok=True)
        self._client: Optional[QdrantClient] = None
        self._collections_created: set = set()

    @property
    def client(self) -> QdrantClient:
        if self._client is None:
            self._client = QdrantClient(path=self._storage_dir)
            logger.info(f"Qdrant local mode: {self._storage_dir}")
        return self._client

    def _get_collection_name(self, logical: str, dim: int = 0) -> str:
        model = _model_slug()
        return _physical_name(logical, model, dim)

    def _ensure_collection(self, collection_name: str, dim: int):
        if collection_name in self._collections_created:
            return
        try:
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
            )
            self._collections_created.add(collection_name)
            logger.info(f"Qdrant collection created: {collection_name} (dim={dim})")
        except Exception:
            # Already exists
            self._collections_created.add(collection_name)

    def health_check(self) -> Dict[str, Any]:
        try:
            collections = self.client.get_collections()
            return {
                "ok": True,
                "backend": "qdrant",
                "path": self._storage_dir,
                "collections": len(collections.collections),
            }
        except Exception as e:
            return {"ok": False, "backend": "qdrant", "error": str(e)}

    def upsert_chunks(
        self, collection_name: str, points: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        if not points:
            return {"upserted": 0}

        dim = len(points[0]["vector"])
        phys = self._get_collection_name(collection_name, dim=dim)
        self._ensure_collection(phys, dim)

        qdrant_points = []
        for p in points:
            payload = p.get("payload", {})
            flat = {}
            for k, v in payload.items():
                if isinstance(v, bool):
                    flat[k] = str(v).lower()
                elif isinstance(v, (str, int, float)):
                    flat[k] = v
                elif v is None:
                    continue
                else:
                    flat[k] = str(v)

            qdrant_points.append(PointStruct(
                id=_to_uuid(p["point_id"]),
                vector=p["vector"],
                payload={"_point_id": p["point_id"], **flat, "text": p.get("text", "")},
            ))

        self.client.upsert(collection_name=phys, points=qdrant_points)
        return {"upserted": len(qdrant_points)}

    def search(
        self,
        collection_name: str,
        query_vector: List[float],
        filters: Dict[str, Any],
        top_k: int,
    ) -> List[Dict[str, Any]]:
        dim = len(query_vector)
        phys = self._get_collection_name(collection_name, dim=dim)

        must_conditions = []
        for key, value in filters.items():
            if value is None:
                continue
            if isinstance(value, list):
                must_conditions.append(FieldCondition(
                    key=key,
                    match=MatchAny(any=[str(v).lower() if isinstance(v, bool) else v for v in value]),
                ))
            elif isinstance(value, bool):
                must_conditions.append(FieldCondition(key=key, match=MatchValue(value=str(value).lower())))
            else:
                must_conditions.append(FieldCondition(key=key, match=MatchValue(value=value)))

        query_filter = Filter(must=must_conditions) if must_conditions else None

        try:
            results = self.client.query_points(
                collection_name=phys,
                query=query_vector,
                limit=top_k,
                query_filter=query_filter,
                with_payload=True,
            ).points
        except Exception:
            try:
                # Fallback for older qdrant-client versions
                results = self.client.search(
                    collection_name=phys,
                    query_vector=query_vector,
                    limit=top_k,
                    query_filter=query_filter,
                    with_payload=True,
                )
            except Exception:
                return []

        matches = []
        for r in results:
            payload = r.payload or {}
            # Unflatten
            unflat = dict(payload)
            if "is_active" in unflat:
                unflat["is_active"] = unflat["is_active"] == "true"
            if "is_reference" in unflat:
                unflat["is_reference"] = unflat["is_reference"] == "true"

            matches.append({
                "point_id": payload.get("_point_id", str(r.id)),
                "text": payload.get("text", ""),
                "payload": unflat,
                "score": r.score,
            })

        return matches

    def mark_inactive_by_source_version(
        self, collection_name: str, source_id: str, version_id: str,
    ) -> Dict[str, Any]:
        # 扫描所有 physical collection
        updated = 0
        prefix = f"{collection_name}__"
        for coll in self.client.get_collections().collections:
            name = coll.name
            if not name.startswith(prefix):
                continue
            try:
                self.client.set_payload(
                    collection_name=name,
                    payload={"is_active": "false"},
                    points=Filter(must=[
                        FieldCondition(key="source_id", match=MatchValue(value=source_id)),
                        FieldCondition(key="version_id", match=MatchValue(value=version_id)),
                    ]),
                )
                updated += 1
            except Exception as e:
                logger.warning(f"Qdrant mark_inactive failed for {name}: {e}")
        return {"updated": updated}
