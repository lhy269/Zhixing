from backend.app.tools.vector_store.in_memory_store import InMemoryVectorStore


def test_vector_store_upsert_search_and_filter():
    store = InMemoryVectorStore()

    store.upsert_chunks(
        collection_name="knowledge_chunks",
        points=[
            {
                "point_id": "v1:0",
                "vector": [1.0, 0.0],
                "text": "风险是数据标注滞后。",
                "payload": {
                    "workspace_id": "ws-1",
                    "source_id": "s-1",
                    "version_id": "v1",
                    "chunk_id": "c-1",
                    "is_active": True,
                },
            },
            {
                "point_id": "v2:0",
                "vector": [0.0, 1.0],
                "text": "预算已经审批。",
                "payload": {
                    "workspace_id": "ws-2",
                    "source_id": "s-2",
                    "version_id": "v2",
                    "chunk_id": "c-2",
                    "is_active": True,
                },
            },
        ],
    )

    results = store.search(
        collection_name="knowledge_chunks",
        query_vector=[1.0, 0.0],
        filters={"workspace_id": "ws-1", "is_active": True},
        top_k=5,
    )

    assert len(results) == 1
    assert results[0]["payload"]["chunk_id"] == "c-1"


def test_vector_store_marks_version_inactive_without_deleting_points():
    store = InMemoryVectorStore()
    store.upsert_chunks(
        collection_name="knowledge_chunks",
        points=[
            {
                "point_id": "v1:0",
                "vector": [1.0, 0.0],
                "text": "旧版本内容。",
                "payload": {
                    "workspace_id": "ws-1",
                    "source_id": "s-1",
                    "version_id": "v1",
                    "chunk_id": "c-1",
                    "is_active": True,
                },
            }
        ],
    )

    result = store.mark_inactive_by_source_version(
        collection_name="knowledge_chunks",
        source_id="s-1",
        version_id="v1",
    )

    assert result["updated"] == 1
    assert store.collections["knowledge_chunks"]["v1:0"]["payload"]["is_active"] is False
    assert store.search("knowledge_chunks", [1.0, 0.0], {"workspace_id": "ws-1", "is_active": True}, 5) == []
