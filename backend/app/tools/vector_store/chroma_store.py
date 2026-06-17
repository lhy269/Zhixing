"""
ChromaDB-backed Vector Store

实现 VectorStore Protocol，使用 ChromaDB 作为后端。
"""

import logging
import threading
from typing import Any, Dict, List, Optional

import chromadb

from ...core.config import settings

logger = logging.getLogger(__name__)
_lock = threading.Lock()


def _embedding_dim(vector: List[float]) -> int:
    """获取 vector 维度。"""
    return len(vector)


def _model_slug() -> str:
    """获取当前 embedding 模型简称。"""
    model = settings.EMBEDDING_MODEL
    return model.replace("-", "_").replace(":", "_")[:40]


def _physical_name(logical_name: str, model: str, dim: int) -> str:
    """构建物理 collection 名。"""
    return f"{logical_name}__{model}__{dim}"


class ChromaVectorStore:
    """ChromaDB-backed vector store implementing the VectorStore protocol."""

    def __init__(self, chroma_dir: Optional[str] = None):
        self._chroma_dir = chroma_dir or settings.CHROMA_DIR
        self._client: Optional[chromadb.PersistentClient] = None
        self._collections: Dict[str, chromadb.Collection] = {}
        self._physical_names: Dict[str, str] = {}  # logical → physical

    @property
    def client(self) -> chromadb.PersistentClient:
        if self._client is None:
            import uuid
            import os
            # 使用子目录隔离，避免崩溃后残留的 SQLite journal 导致新连接崩溃
            self._chroma_dir = os.path.join(self._chroma_dir, f"v{chromadb.__version__}")
            os.makedirs(self._chroma_dir, exist_ok=True)
            try:
                self._client = chromadb.PersistentClient(
                    path=self._chroma_dir,
                    settings=chromadb.Settings(
                        anonymized_telemetry=False,
                        allow_reset=True,
                    ),
                )
                logger.info(f"ChromaDB 客户端初始化完成: {self._chroma_dir}")
            except Exception as e:
                logger.error(f"ChromaDB 初始化失败: {e}")
                raise
        return self._client

    def _resolve_collection(self, logical_name: str, dim: int = 0) -> str:
        """解析 physical collection 名（key = logical::model::dim）。"""
        model = _model_slug()
        key = f"{logical_name}::{model}::{dim}"
        if key not in self._physical_names:
            physical = _physical_name(logical_name, model, dim)
            self._physical_names[key] = physical
            logger.info(
                f"Chroma collection resolved: {logical_name} -> {physical}"
            )
        return self._physical_names[key]

    def _get_collection(self, collection_name: str, dim: int = 0) -> chromadb.Collection:
        """获取或创建物理 collection（线程安全）。"""
        physical = self._resolve_collection(collection_name, dim)
        if physical not in self._collections:
            with _lock:
                if physical not in self._collections:
                    self._collections[physical] = self.client.get_or_create_collection(
                        name=physical,
                        metadata={
                            "hnsw:space": "cosine",
                            "logical_collection": collection_name,
                            "embedding_model": settings.EMBEDDING_MODEL,
                            "embedding_dim": str(dim),
                        },
                    )
        return self._collections[physical]

    def health_check(self) -> Dict[str, Any]:
        """返回健康状态。"""
        try:
            # 尝试访问客户端
            self.client.heartbeat()
            return {
                "ok": True,
                "backend": "chromadb",
                "path": self._chroma_dir,
            }
        except Exception as e:
            return {
                "ok": False,
                "backend": "chromadb",
                "path": self._chroma_dir,
                "error": str(e),
            }

    def upsert_chunks(
        self, collection_name: str, points: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        批量写入向量点。

        Args:
            collection_name: 集合名称
            points: 向量点列表，每个点包含：
                - point_id: str
                - vector: List[float]
                - text: str
                - payload: dict

        Returns:
            {"upserted": int}
        """
        if not points:
            return {"upserted": 0}

        dim = _embedding_dim(points[0]["vector"])
        collection = self._get_collection(collection_name, dim=dim)

        # 拆分为四个列表
        ids = []
        embeddings = []
        documents = []
        metadatas = []

        for point in points:
            ids.append(point["point_id"])
            embeddings.append(point["vector"])
            documents.append(point["text"])
            # ChromaDB 的 metadata 只支持基本类型，需要展平 payload
            metadatas.append(self._flatten_payload(point.get("payload", {})))

        # 批量写入（ChromaDB 有批量大小限制，分批处理）
        batch_size = 500
        upserted = 0

        for i in range(0, len(ids), batch_size):
            batch_ids = ids[i:i + batch_size]
            batch_embeddings = embeddings[i:i + batch_size]
            batch_documents = documents[i:i + batch_size]
            batch_metadatas = metadatas[i:i + batch_size]

            try:
                collection.upsert(
                    ids=batch_ids,
                    embeddings=batch_embeddings,
                    documents=batch_documents,
                    metadatas=batch_metadatas,
                )
                upserted += len(batch_ids)
            except Exception as e:
                logger.error(f"ChromaDB upsert 失败: {e}")
                raise

        return {"upserted": upserted}

    def search(
        self,
        collection_name: str,
        query_vector: List[float],
        filters: Dict[str, Any],
        top_k: int,
    ) -> List[Dict[str, Any]]:
        """
        语义检索。

        Args:
            collection_name: 集合名称
            query_vector: 查询向量
            filters: 过滤条件
            top_k: 返回数量

        Returns:
            匹配结果列表，每个结果包含：
                - point_id: str
                - text: str
                - payload: dict
                - score: float
        """
        dim = _embedding_dim(query_vector)
        collection = self._get_collection(collection_name, dim=dim)
        where = self._build_where_clause(filters)

        try:
            results = collection.query(
                query_embeddings=[query_vector],
                n_results=top_k,
                where=where if where else None,
                include=["documents", "metadatas", "distances"],
            )
        except Exception as e:
            logger.error(f"ChromaDB query 失败: {e}")
            raise

        # 转换结果格式
        matches = []
        if results and results["ids"] and results["ids"][0]:
            ids = results["ids"][0]
            documents = results["documents"][0] if results["documents"] else []
            metadatas = results["metadatas"][0] if results["metadatas"] else []
            distances = results["distances"][0] if results["distances"] else []

            for i in range(len(ids)):
                # ChromaDB 返回的是距离，需要转换为相似度分数
                # cosine distance = 1 - cosine similarity
                distance = distances[i] if i < len(distances) else 0
                score = 1 - distance

                # 还原 payload
                metadata = metadatas[i] if i < len(metadatas) else {}
                payload = self._unflatten_payload(metadata)

                matches.append({
                    "point_id": ids[i],
                    "text": documents[i] if i < len(documents) else "",
                    "payload": payload,
                    "score": score,
                })

        return matches

    def mark_inactive_by_source_version(
        self,
        collection_name: str,
        source_id: str,
        version_id: str,
    ) -> Dict[str, Any]:
        """
        标记指定版本的向量为 inactive。

        Args:
            collection_name: 集合名称
            source_id: 知识源 ID
            version_id: 版本 ID

        Returns:
            {"updated": int}
        """
        # 查找所有匹配此 logical name 的物理 collection
        prefix = f"{collection_name}__"
        physical_collections = [
            c for c in self.client.list_collections()
            if c.name.startswith(prefix)
        ]

        if not physical_collections:
            # 回退：尝试无维度后缀的旧格式 collection
            collection = self._get_collection(collection_name, dim=0)
            physical_collections = [collection]

        updated_total = 0
        for collection in physical_collections:
            try:
                results = collection.get(
                    where={"$and": [{"source_id": source_id}, {"version_id": version_id}]},
                    include=["metadatas"],
                )

                if not results["ids"]:
                    continue

                updated_metadatas = []
                for metadata in results["metadatas"]:
                    metadata["is_active"] = "false"
                    updated_metadatas.append(metadata)

                collection.update(ids=results["ids"], metadatas=updated_metadatas)
                updated_total += len(results["ids"])

            except Exception as e:
                logger.warning(f"ChromaDB mark_inactive partial failure: {e}")
                continue

        return {"updated": updated_total}

    def _flatten_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        展平 payload 为 ChromaDB 兼容的格式。

        ChromaDB 的 metadata 只支持 str, int, float, bool 类型。
        注意：bool 类型统一转为字符串，避免查询时类型不一致。
        """
        flattened = {}
        for key, value in payload.items():
            if isinstance(value, bool):
                # 布尔值统一转为字符串，确保存储和查询类型一致
                flattened[key] = str(value).lower()
            elif isinstance(value, (str, int, float)):
                flattened[key] = value
            elif value is None:
                # ChromaDB 不支持 None，跳过
                continue
            else:
                # 其他类型转为字符串
                flattened[key] = str(value)
        return flattened

    def _unflatten_payload(self, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        还原 metadata 为 payload 格式。
        """
        payload = {}
        for key, value in metadata.items():
            # 还原特殊字段的类型
            if key == "is_active":
                payload[key] = value == "true" if isinstance(value, str) else bool(value)
            elif key in ("page_start", "page_end"):
                try:
                    payload[key] = int(value) if value is not None else None
                except (ValueError, TypeError):
                    payload[key] = value
            else:
                payload[key] = value
        return payload

    def _build_where_clause(self, filters: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        构建 ChromaDB 的 where 条件。

        Args:
            filters: 过滤条件字典

        Returns:
            ChromaDB 兼容的 where 条件
        """
        if not filters:
            return None

        conditions = []

        for key, value in filters.items():
            if value is None:
                continue

            if isinstance(value, list):
                # 列表条件使用 $in
                if len(value) == 1:
                    conditions.append({key: value[0]})
                elif len(value) > 1:
                    conditions.append({key: {"$in": value}})
            elif isinstance(value, bool):
                # 布尔值转为字符串（ChromaDB 存储时使用字符串）
                conditions.append({key: str(value).lower()})
            else:
                conditions.append({key: value})

        if not conditions:
            return None
        elif len(conditions) == 1:
            return conditions[0]
        else:
            return {"$and": conditions}


# 全局实例
chroma_vector_store = ChromaVectorStore()
