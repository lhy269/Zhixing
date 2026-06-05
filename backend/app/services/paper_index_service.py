"""
Paper Index Service

论文索引服务，负责 chunk 切分、embedding 和入库。
"""

import uuid
from typing import List, Dict, Any
from sqlalchemy.orm import Session
from ..repositories.paper_repo import PaperRepository
from ..repositories.paper_chunk_repo import PaperChunkRepository
from ..tools.document.pdf_to_markdown import pdf_to_markdown_tool
from ..tools.document.pdf_chunker import pdf_chunker_tool
from ..tools.rag.chunk_embedder import chunk_embedder_tool
from ..core.exceptions import NotFoundException


class PaperIndexService:
    """论文索引服务"""

    def __init__(self, db: Session):
        self.paper_repo = PaperRepository(db)
        self.chunk_repo = PaperChunkRepository(db)

    def index_paper(self, paper_id: str) -> Dict[str, Any]:
        """
        索引论文

        Args:
            paper_id: 论文 ID

        Returns:
            Dict: 索引结果

        Raises:
            NotFoundException: 论文不存在
        """
        # 1. 获取论文信息
        paper = self.paper_repo.get_by_id(paper_id)
        if not paper:
            raise NotFoundException("Paper", paper_id)

        # 2. 获取 PDF 路径
        pdf_path = paper.pdf_path
        if not pdf_path:
            return {
                "success": False,
                "error": "No PDF file found for this paper",
            }

        # 3. 转换 PDF 为 Markdown
        markdown_result = pdf_to_markdown_tool.run(pdf_path=pdf_path)

        if not markdown_result.success:
            return {
                "success": False,
                "error": f"PDF to Markdown conversion failed: {markdown_result.error}",
            }

        markdown_text = markdown_result.data.get("markdown", "")

        # 4. 使用 Markdown 切分
        chunk_result = pdf_chunker_tool.run(
            paper_id=paper_id,
            markdown=markdown_text,
        )

        if not chunk_result.success:
            return {
                "success": False,
                "error": f"Chunking failed: {chunk_result.error}",
            }

        chunks = chunk_result.data.get("chunks", [])

        # 5. 删除旧的 chunks
        self.chunk_repo.delete_by_paper_id(paper_id)

        # 6. 保存 chunks 到数据库
        chunks_data = []
        for chunk in chunks:
            chunk_id = str(uuid.uuid4())
            chunks_data.append({
                "id": chunk_id,
                "paper_id": paper_id,
                "workspace_id": paper.workspace_id,
                "chunk_index": chunk["chunk_index"],
                "section_title": chunk.get("section_title"),
                "page_start": chunk.get("page_start"),
                "page_end": chunk.get("page_end"),
                "text": chunk["text"],
                "token_count": chunk.get("token_count"),
                "chroma_collection": "paper_chunks",
                "chroma_document_id": f"{paper_id}_{chunk['chunk_index']}",
                "embedding_model": "text-embedding-3-small",
            })

        self.chunk_repo.create_batch(chunks_data)

        # 7. 向量化并写入 ChromaDB
        embed_result = chunk_embedder_tool.run(
            paper_id=paper_id,
            workspace_id=paper.workspace_id,
            chunks=chunks,
        )

        if not embed_result.success:
            return {
                "success": False,
                "error": f"Embedding failed: {embed_result.error}",
            }

        return {
            "success": True,
            "paper_id": paper_id,
            "chunks_indexed": len(chunks),
            "tool_called": ["pdf_to_markdown", "pdf_chunker", "chunk_embedder"],
        }

    def get_paper_chunks(self, paper_id: str) -> List[Dict[str, Any]]:
        """
        获取论文的所有 chunks

        Args:
            paper_id: 论文 ID

        Returns:
            List[Dict]: chunks 列表
        """
        chunks = self.chunk_repo.get_by_paper_id(paper_id)
        return [
            {
                "id": chunk.id,
                "chunk_index": chunk.chunk_index,
                "section_title": chunk.section_title,
                "page_start": chunk.page_start,
                "page_end": chunk.page_end,
                "text": chunk.text,
                "token_count": chunk.token_count,
            }
            for chunk in chunks
        ]
