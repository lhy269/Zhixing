"""
ChromaVectorStore 测试

测试 ChromaDB 适配器的功能。
使用 monkeypatch 替代真实的 ChromaDB 客户端。
"""

import pytest
from unittest.mock import MagicMock, patch
from app.tools.vector_store.chroma_store import ChromaVectorStore


class FakeChromaCollection:
    """模拟 ChromaDB Collection"""

    def __init__(self, name: str = ""):
        self.name = name
        self.data = {}

    def upsert(self, ids, embeddings, documents, metadatas):
        for i, id in enumerate(ids):
            self.data[id] = {
                "id": id,
                "embedding": embeddings[i],
                "document": documents[i],
                "metadata": metadatas[i],
            }

    def query(self, query_embeddings, n_results, where=None, include=None):
        # 简单实现：返回所有数据（不过滤）
        items = list(self.data.values())

        # 计算相似度（简化版：使用点积）
        query = query_embeddings[0]
        scored_items = []
        for item in items:
            dot = sum(a * b for a, b in zip(query, item["embedding"]))
            scored_items.append((dot, item))

        scored_items.sort(key=lambda x: x[0], reverse=True)
        top_items = scored_items[:n_results]

        return {
            "ids": [[item["id"] for _, item in top_items]],
            "documents": [[item["document"] for _, item in top_items]],
            "metadatas": [[item["metadata"] for _, item in top_items]],
            "distances": [[1 - score for score, _ in top_items]],
        }

    def get(self, where=None, include=None):
        items = list(self.data.values())
        return {
            "ids": [item["id"] for item in items],
            "metadatas": [item["metadata"] for item in items],
        }

    def update(self, ids, metadatas):
        for i, id in enumerate(ids):
            if id in self.data:
                self.data[id]["metadata"] = metadatas[i]


class FakeChromaClient:
    """模拟 ChromaDB Client"""

    def __init__(self):
        self.collections = {}

    def heartbeat(self):
        return 1

    def list_collections(self):
        return list(self.collections.values())

    def get_or_create_collection(self, name, metadata=None):
        if name not in self.collections:
            self.collections[name] = FakeChromaCollection(name=name)
        return self.collections[name]


def test_chroma_vector_store_health_check():
    """测试健康检查"""
    store = ChromaVectorStore.__new__(ChromaVectorStore)
    store._chroma_dir = "/tmp/test"
    store._client = FakeChromaClient()
    store._collections = {}
    store._physical_names = {}

    result = store.health_check()

    assert result["ok"] is True
    assert result["backend"] == "chromadb"


def test_chroma_vector_store_upsert_chunks():
    """测试写入向量"""
    store = ChromaVectorStore.__new__(ChromaVectorStore)
    store._chroma_dir = "/tmp/test"
    store._client = FakeChromaClient()
    store._collections = {}
    store._physical_names = {}

    points = [
        {
            "point_id": "v1:0",
            "vector": [0.1, 0.2, 0.3],
            "text": "这是第一个 chunk",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "chunk_id": "v1:0",
                "is_active": True,
            },
        },
        {
            "point_id": "v1:1",
            "vector": [0.4, 0.5, 0.6],
            "text": "这是第二个 chunk",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "chunk_id": "v1:1",
                "is_active": True,
            },
        },
    ]

    result = store.upsert_chunks("test_collection", points)

    assert result["upserted"] == 2
    # 物理 collection 名现在包含 model + dim
    phys_names = list(store._client.collections.keys())
    assert any("test_collection" in n and "3" in n for n in phys_names), f"physical names: {phys_names}"


def test_chroma_vector_store_search():
    """测试语义检索"""
    store = ChromaVectorStore.__new__(ChromaVectorStore)
    store._chroma_dir = "/tmp/test"
    store._client = FakeChromaClient()
    store._collections = {}
    store._physical_names = {}

    # 先写入数据
    points = [
        {
            "point_id": "v1:0",
            "vector": [1.0, 0.0, 0.0],
            "text": "第一个 chunk",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "is_active": "true",
            },
        },
        {
            "point_id": "v1:1",
            "vector": [0.0, 1.0, 0.0],
            "text": "第二个 chunk",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "is_active": "true",
            },
        },
    ]

    store.upsert_chunks("test_collection", points)

    # 检索
    results = store.search(
        collection_name="test_collection",
        query_vector=[1.0, 0.0, 0.0],
        filters={"workspace_id": "default"},
        top_k=5,
    )

    assert len(results) > 0
    assert "point_id" in results[0]
    assert "text" in results[0]
    assert "payload" in results[0]
    assert "score" in results[0]


def test_chroma_vector_store_mark_inactive():
    """测试标记为 inactive"""
    store = ChromaVectorStore.__new__(ChromaVectorStore)
    store._chroma_dir = "/tmp/test"
    store._client = FakeChromaClient()
    store._collections = {}
    store._physical_names = {}

    # 先写入数据
    points = [
        {
            "point_id": "v1:0",
            "vector": [0.1, 0.2, 0.3],
            "text": "chunk 1",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "is_active": "true",
            },
        },
        {
            "point_id": "v1:1",
            "vector": [0.4, 0.5, 0.6],
            "text": "chunk 2",
            "payload": {
                "workspace_id": "default",
                "source_id": "source-1",
                "version_id": "v1",
                "is_active": "true",
            },
        },
    ]

    store.upsert_chunks("test_collection", points)

    # 标记为 inactive
    result = store.mark_inactive_by_source_version(
        collection_name="test_collection",
        source_id="source-1",
        version_id="v1",
    )

    assert result["updated"] == 2


def test_chroma_vector_store_flatten_payload():
    """测试 payload 展平"""
    store = ChromaVectorStore.__new__(ChromaVectorStore)

    payload = {
        "workspace_id": "default",
        "source_id": "source-1",
        "version_id": "v1",
        "chunk_id": "v1:0",
        "is_active": True,
        "page_start": 1,
        "page_end": 5,
        "metadata": {"key": "value"},  # 嵌套 dict 会被转为字符串
    }

    flattened = store._flatten_payload(payload)

    assert flattened["workspace_id"] == "default"
    assert flattened["is_active"] == "true"  # bool 统一转为字符串
    assert flattened["page_start"] == 1
    assert flattened["metadata"] == "{'key': 'value'}"  # 转为字符串


def test_chroma_vector_store_unflatten_payload():
    """测试 payload 还原"""
    store = ChromaVectorStore.__new__(ChromaVectorStore)

    metadata = {
        "workspace_id": "default",
        "source_id": "source-1",
        "version_id": "v1",
        "is_active": "true",
        "page_start": "1",
        "page_end": "5",
    }

    payload = store._unflatten_payload(metadata)

    assert payload["workspace_id"] == "default"
    assert payload["is_active"] is True  # 字符串转为布尔值
    assert payload["page_start"] == 1  # 字符串转为整数
    assert payload["page_end"] == 5


def test_chroma_vector_store_build_where_clause():
    """测试构建 where 条件"""
    store = ChromaVectorStore.__new__(ChromaVectorStore)

    # 单条件
    filters = {"workspace_id": "default"}
    where = store._build_where_clause(filters)
    assert where == {"workspace_id": "default"}

    # 多条件
    filters = {"workspace_id": "default", "is_active": True}
    where = store._build_where_clause(filters)
    assert "$and" in where
    assert len(where["$and"]) == 2

    # 列表条件
    filters = {"source_id": ["s1", "s2"]}
    where = store._build_where_clause(filters)
    assert where == {"source_id": {"$in": ["s1", "s2"]}}

    # 空条件
    filters = {}
    where = store._build_where_clause(filters)
    assert where is None


class TestDimensionIsolation:
    """同 store 同 logical collection，不同 dim 必须返回不同 physical collection。"""

    def test_same_store_different_dims(self):
        store = ChromaVectorStore.__new__(ChromaVectorStore)
        store._chroma_dir = "/tmp/test"
        store._client = FakeChromaClient()
        store._collections = {}
        store._physical_names = {}

        phys_3 = store._resolve_collection("knowledge_chunks", dim=3)
        phys_2560 = store._resolve_collection("knowledge_chunks", dim=2560)

        assert phys_3 != phys_2560, (
            f"Same logical collection with different dims must return different physical names, "
            f"got 3→{phys_3}, 2560→{phys_2560}"
        )
        # Both must contain dimension info
        assert "3" in phys_3
        assert "2560" in phys_2560
        assert "knowledge_chunks" in phys_3
        assert "knowledge_chunks" in phys_2560


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
