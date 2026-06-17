from backend.app.tools.rag.rag_retriever import RAGRetrieverTool


class FakeCollection:
    def __init__(self):
        self.query_kwargs = None

    def query(self, **kwargs):
        self.query_kwargs = kwargs
        return {
            "ids": [["paper-1_0"]],
            "documents": [["检索到的片段"]],
            "metadatas": [[{"page_start": 1, "page_end": 2, "section_title": "方法"}]],
            "distances": [[0.2]],
        }


def test_retriever_uses_same_embedding_client_for_query(monkeypatch):
    tool = RAGRetrieverTool()
    collection = FakeCollection()
    monkeypatch.setattr(tool, "get_collection", lambda name: collection)
    monkeypatch.setattr(
        "backend.app.tools.rag.rag_retriever.embedding_client.embed",
        lambda text: [0.1, 0.2, 0.3],
    )

    result = tool.execute(paper_id="paper-1", query="方法是什么？", top_k=3)

    assert result.success is True
    assert collection.query_kwargs["query_embeddings"] == [[0.1, 0.2, 0.3]]
    assert "query_texts" not in collection.query_kwargs
    assert collection.query_kwargs["where"] == {"paper_id": "paper-1"}
