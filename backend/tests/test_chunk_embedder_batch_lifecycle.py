from backend.app.tools.rag.chunk_embedder import ChunkEmbedderTool


class FakeCollection:
    def __init__(self):
        self.deleted = []
        self.added = []

    def get(self, where):
        return {"ids": ["old-1", "old-2"]}

    def delete(self, ids):
        self.deleted.extend(ids)

    def add(self, ids, documents, metadatas, embeddings=None):
        self.added.extend(ids)


def test_embedder_deletes_existing_vectors_only_when_reset_requested(monkeypatch):
    tool = ChunkEmbedderTool()
    collection = FakeCollection()
    monkeypatch.setattr(tool, "get_collection", lambda name: collection)
    monkeypatch.setattr(
        "backend.app.tools.rag.chunk_embedder.embedding_client.embed_batch",
        lambda docs: [[1.0, 0.0] for _ in docs],
    )

    reset_result = tool.execute(
        paper_id="paper-1",
        workspace_id="ws-1",
        chunks=[],
        reset_collection=True,
    )
    batch_result = tool.execute(
        paper_id="paper-1",
        workspace_id="ws-1",
        chunks=[{"chunk_index": 0, "text": "first chunk"}],
        reset_collection=False,
    )

    assert reset_result.success is True
    assert batch_result.success is True
    assert collection.deleted == ["old-1", "old-2"]
    assert collection.added == ["paper-1_0"]


def test_embedder_does_not_delete_existing_vectors_for_regular_batch(monkeypatch):
    tool = ChunkEmbedderTool()
    collection = FakeCollection()
    monkeypatch.setattr(tool, "get_collection", lambda name: collection)
    monkeypatch.setattr(
        "backend.app.tools.rag.chunk_embedder.embedding_client.embed_batch",
        lambda docs: [[1.0, 0.0] for _ in docs],
    )

    result = tool.execute(
        paper_id="paper-1",
        workspace_id="ws-1",
        chunks=[{"chunk_index": 1, "text": "second chunk"}],
    )

    assert result.success is True
    assert collection.deleted == []
    assert collection.added == ["paper-1_1"]
