"""
Chunk Embedder

将文本片段向量化并写入旧版 ChromaDB，支持分批处理。
"""

import gc
import logging
from typing import List, Dict, Any
from ..base import BaseTool, ToolResult
from ...core.llm import embedding_client
from ...core.config import settings

logger = logging.getLogger(__name__)


class ChunkEmbedderTool(BaseTool):
    """片段向量化工具"""

    name = "chunk_embedder"
    description = "将文本片段向量化并写入旧版 ChromaDB"
    parameters = {
        "type": "object",
        "properties": {
            "paper_id": {
                "type": "string",
                "description": "论文 ID"
            },
            "workspace_id": {
                "type": "string",
                "description": "工作区 ID"
            },
            "chunks": {
                "type": "array",
                "description": "文本片段列表",
                "items": {
                    "type": "object"
                }
            },
            "collection_name": {
                "type": "string",
                "description": "ChromaDB 集合名，默认 'paper_chunks'"
            },
            "reset_collection": {
                "type": "boolean",
                "description": "是否在写入前清理该论文的旧向量，默认 false"
            }
        },
        "required": ["paper_id", "workspace_id", "chunks"]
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
                raise RuntimeError("ChromaDB 未安装；当前项目默认使用 Qdrant，只有旧版 Chroma embedder 需要安装 chromadb") from exc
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
        workspace_id: str,
        chunks: List[Dict[str, Any]],
        collection_name: str = "paper_chunks",
        reset_collection: bool = False,
    ) -> ToolResult:
        """
        执行向量化并写入 ChromaDB

        Args:
            paper_id: 论文 ID
            workspace_id: 工作区 ID
            chunks: 文本片段列表
            collection_name: ChromaDB 集合名

        Returns:
            ToolResult: 执行结果
        """
        try:
            # 获取集合
            collection = self.get_collection(collection_name)

            # 整次重建索引时只清理一次，避免流式 batch 互相删除。
            if reset_collection:
                self._delete_paper_chunks(collection, paper_id)

            if not chunks:
                return ToolResult(
                    success=True,
                    data={
                        "paper_id": paper_id,
                        "collection_name": collection_name,
                        "chunks_indexed": 0,
                        "reset_collection": reset_collection,
                    },
                    tool_name=self.name,
                )

            # 分批处理
            batch_size = settings.EMBEDDING_BATCH_SIZE
            total_indexed = 0

            for i in range(0, len(chunks), batch_size):
                batch = chunks[i:i + batch_size]

                ids = []
                documents = []
                metadatas = []
                embeddings = []

                for chunk in batch:
                    chunk_id = f"{paper_id}_{chunk['chunk_index']}"
                    ids.append(chunk_id)
                    documents.append(chunk["text"])
                    metadatas.append({
                        "paper_id": str(paper_id),
                        "workspace_id": str(workspace_id),
                        "chunk_index": int(chunk["chunk_index"]),
                        "page_start": int(chunk.get("page_start") or 0),
                        "page_end": int(chunk.get("page_end") or 0),
                        "section_title": str(chunk.get("section_title") or ""),
                    })

                # 使用 OpenAI embedding API 获取向量
                try:
                    batch_embeddings = embedding_client.embed_batch(documents)
                    embeddings = batch_embeddings
                    logger.debug(f"Embedding batch {i // batch_size + 1}: 获取 {len(batch_embeddings)} 个向量")
                except Exception as e:
                    logger.warning(f"Embedding API 调用失败，使用空向量: {e}")
                    # 如果 embedding API 失败，使用空向量
                    embeddings = None

                # 批量添加（带 embedding）
                if embeddings:
                    collection.add(
                        ids=ids,
                        documents=documents,
                        metadatas=metadatas,
                        embeddings=embeddings,
                    )
                else:
                    # 如果没有 embedding，让 ChromaDB 使用默认的
                    collection.add(
                        ids=ids,
                        documents=documents,
                        metadatas=metadatas,
                    )

                total_indexed += len(batch)
                logger.debug(f"Embedding batch {i // batch_size + 1}: {len(batch)} chunks 写入完成")

                # 清理内存
                del ids, documents, metadatas, embeddings
                gc.collect()

            logger.info(f"Embedding 完成：{total_indexed} chunks 写入 {collection_name}")

            return ToolResult(
                success=True,
                data={
                    "paper_id": paper_id,
                    "collection_name": collection_name,
                    "chunks_indexed": total_indexed,
                },
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _delete_paper_chunks(self, collection, paper_id: str):
        """
        删除指定论文的所有 chunks

        Args:
            collection: ChromaDB 集合
            paper_id: 论文 ID
        """
        try:
            # 查询该论文的所有 chunks
            results = collection.get(
                where={"paper_id": paper_id}
            )

            if results and results["ids"]:
                collection.delete(ids=results["ids"])
        except Exception:
            # 如果删除失败，忽略错误
            pass


# 创建全局实例
chunk_embedder_tool = ChunkEmbedderTool()
