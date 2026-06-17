"""Vector store adapters for RAG indexing and retrieval."""

from .base import VectorStore
from .in_memory_store import InMemoryVectorStore
from .qdrant_store import QdrantVectorStore

try:
    from .chroma_store import ChromaVectorStore
except Exception:
    ChromaVectorStore = None

__all__ = ["VectorStore", "InMemoryVectorStore", "QdrantVectorStore", "ChromaVectorStore"]
