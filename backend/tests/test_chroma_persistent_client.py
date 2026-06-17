from types import SimpleNamespace

from backend.app.tools.rag import chunk_embedder as chunk_embedder_module
from backend.app.tools.rag import rag_retriever as rag_retriever_module
from backend.app.tools.rag.chunk_embedder import ChunkEmbedderTool
from backend.app.tools.rag.rag_retriever import RAGRetrieverTool


def test_chunk_embedder_uses_persistent_chroma_client(monkeypatch):
    captured = {}

    def forbidden_client():
        raise AssertionError("chromadb.Client should not be used for RAG persistence")

    def fake_persistent_client(path):
        captured["path"] = path
        return "persistent-client"

    monkeypatch.setattr(chunk_embedder_module, "settings", SimpleNamespace(CHROMA_DIR="./storage/chroma-test"))
    monkeypatch.setattr(chunk_embedder_module.chromadb, "Client", forbidden_client)
    monkeypatch.setattr(chunk_embedder_module.chromadb, "PersistentClient", fake_persistent_client)

    tool = ChunkEmbedderTool()

    assert tool.client == "persistent-client"
    assert captured["path"] == "./storage/chroma-test"


def test_rag_retriever_uses_persistent_chroma_client(monkeypatch):
    captured = {}

    def forbidden_client():
        raise AssertionError("chromadb.Client should not be used for RAG persistence")

    def fake_persistent_client(path):
        captured["path"] = path
        return "persistent-client"

    monkeypatch.setattr(rag_retriever_module, "settings", SimpleNamespace(CHROMA_DIR="./storage/chroma-test"), raising=False)
    monkeypatch.setattr(rag_retriever_module.chromadb, "Client", forbidden_client)
    monkeypatch.setattr(rag_retriever_module.chromadb, "PersistentClient", fake_persistent_client)

    tool = RAGRetrieverTool()

    assert tool.client == "persistent-client"
    assert captured["path"] == "./storage/chroma-test"
