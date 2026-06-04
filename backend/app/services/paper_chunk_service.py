"""
Paper Chunk Service

论文片段服务，负责检索相关片段。
"""

from typing import List, Dict, Any
from sqlalchemy.orm import Session
from ..repositories.paper_repo import PaperRepository
from ..repositories.paper_chunk_repo import PaperChunkRepository
from ..tools.rag.rag_retriever import rag_retriever_tool
from ..core.exceptions import NotFoundException


class PaperChunkService:
    """论文片段服务"""

    def __init__(self, db: Session):
        self.paper_repo = PaperRepository(db)
        self.chunk_repo = PaperChunkRepository(db)

    def get_paper_chunks(self, paper_id: str) -> List[Dict[str, Any]]:
        """
        获取论文的所有 chunks

        Args:
            paper_id: 论文 ID

        Returns:
            List[Dict]: chunks 列表

        Raises:
            NotFoundException: 论文不存在
        """
        # 检查论文是否存在
        paper = self.paper_repo.get_by_id(paper_id)
        if not paper:
            raise NotFoundException("Paper", paper_id)

        chunks = self.chunk_repo.get_by_paper_id(paper_id)
        return [
            {
                "id": chunk.id,
                "paper_id": chunk.paper_id,
                "workspace_id": chunk.workspace_id,
                "chunk_index": chunk.chunk_index,
                "section_title": chunk.section_title,
                "page_start": chunk.page_start,
                "page_end": chunk.page_end,
                "text": chunk.text,
                "token_count": chunk.token_count,
                "created_at": chunk.created_at,
            }
            for chunk in chunks
        ]

    def retrieve_chunks(
        self,
        paper_id: str,
        query: str,
        top_k: int = 5,
    ) -> Dict[str, Any]:
        """
        检索相关片段

        Args:
            paper_id: 论文 ID
            query: 查询文本
            top_k: 返回数量

        Returns:
            Dict: 检索结果

        Raises:
            NotFoundException: 论文不存在
        """
        # 检查论文是否存在
        paper = self.paper_repo.get_by_id(paper_id)
        if not paper:
            raise NotFoundException("Paper", paper_id)

        # 执行检索
        result = rag_retriever_tool.run(
            paper_id=paper_id,
            query=query,
            top_k=top_k,
        )

        if not result.success:
            return {
                "success": False,
                "error": result.error,
                "tool_called": ["rag_retriever"],
            }

        return {
            "success": True,
            "paper_id": paper_id,
            "query": query,
            "results": result.data.get("results", []),
            "total": result.data.get("total", 0),
            "tool_called": ["rag_retriever"],
        }
