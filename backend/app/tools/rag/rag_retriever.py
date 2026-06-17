"""
RAG Retriever

根据用户 query 检索相关 chunks。
"""

from typing import List, Dict, Any
from ..base import BaseTool, ToolResult
from ...core.llm import embedding_client
from ...core.config import settings


class RAGRetrieverTool(BaseTool):
    """语义检索工具"""

    name = "rag_retriever"
    description = "根据用户 query 检索相关 chunks"
    parameters = {
        "type": "object",
        "properties": {
            "paper_id": {
                "type": "string",
                "description": "论文 ID"
            },
            "query": {
                "type": "string",
                "description": "查询文本"
            },
            "top_k": {
                "type": "integer",
                "description": "返回数量，默认 5"
            },
            "collection_name": {
                "type": "string",
                "description": "ChromaDB 集合名，默认 'paper_chunks'"
            }
        },
        "required": ["paper_id", "query"]
    }

    def __init__(self):
        super().__init__()
        self._client = None
        self._collections = {}

    @property
    def client(self):
        """获取 ChromaDB 客户端"""
        if self._client is None:
            try:
                import chromadb
            except ModuleNotFoundError as exc:
                raise RuntimeError("ChromaDB 未安装；当前项目默认使用 Qdrant，只有旧版 Chroma retriever 需要安装 chromadb") from exc
            self._client = chromadb.PersistentClient(path=settings.CHROMA_DIR)
        return self._client

    def get_collection(self, name: str):
        """获取或创建集合"""
        if name not in self._collections:
            self._collections[name] = self.client.get_or_create_collection(name)
        return self._collections[name]

    def execute(
        self,
        paper_id: str,
        query: str,
        top_k: int = 5,
        collection_name: str = "paper_chunks",
    ) -> ToolResult:
        """
        执行语义检索

        Args:
            paper_id: 论文 ID
            query: 查询文本
            top_k: 返回数量
            collection_name: ChromaDB 集合名

        Returns:
            ToolResult: 检索结果
        """
        try:
            # 获取集合
            collection = self.get_collection(collection_name)

            query_embedding = embedding_client.embed(query)

            # 查询
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                where={"paper_id": paper_id},
            )

            # 构建返回结果
            retrieve_results = []
            if results and results["ids"] and results["ids"][0]:
                for i in range(len(results["ids"][0])):
                    retrieve_results.append({
                        "chunk_id": results["ids"][0][i],
                        "text": results["documents"][0][i],
                        "page_start": results["metadatas"][0][i].get("page_start"),
                        "page_end": results["metadatas"][0][i].get("page_end"),
                        "section_title": results["metadatas"][0][i].get("section_title"),
                        "score": 1 - results["distances"][0][i] if results["distances"] else 0.0,
                    })

            return ToolResult(
                success=True,
                data={
                    "paper_id": paper_id,
                    "query": query,
                    "results": retrieve_results,
                    "total": len(retrieve_results),
                },
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )


# 创建全局实例
rag_retriever_tool = RAGRetrieverTool()
