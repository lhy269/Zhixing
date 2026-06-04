"""
PaperChunk Repository

封装 PaperChunk 的数据库读写操作。
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.paper_chunk import PaperChunk


class PaperChunkRepository:
    """论文片段仓库"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, chunk_data: dict) -> PaperChunk:
        """
        创建论文片段

        Args:
            chunk_data: 片段数据

        Returns:
            PaperChunk: 创建的片段
        """
        chunk = PaperChunk(**chunk_data)
        self.db.add(chunk)
        self.db.commit()
        self.db.refresh(chunk)
        return chunk

    def create_batch(self, chunks_data: List[dict]) -> List[PaperChunk]:
        """
        批量创建论文片段

        Args:
            chunks_data: 片段数据列表

        Returns:
            List[PaperChunk]: 创建的片段列表
        """
        chunks = [PaperChunk(**data) for data in chunks_data]
        self.db.add_all(chunks)
        self.db.commit()
        return chunks

    def get_by_paper_id(self, paper_id: str) -> List[PaperChunk]:
        """
        获取论文的所有片段

        Args:
            paper_id: 论文 ID

        Returns:
            List[PaperChunk]: 片段列表
        """
        return (
            self.db.query(PaperChunk)
            .filter(PaperChunk.paper_id == paper_id)
            .order_by(PaperChunk.chunk_index)
            .all()
        )

    def get_by_id(self, chunk_id: str) -> Optional[PaperChunk]:
        """
        根据 ID 获取片段

        Args:
            chunk_id: 片段 ID

        Returns:
            Optional[PaperChunk]: 片段或 None
        """
        return self.db.query(PaperChunk).filter(PaperChunk.id == chunk_id).first()

    def delete_by_paper_id(self, paper_id: str) -> int:
        """
        删除论文的所有片段

        Args:
            paper_id: 论文 ID

        Returns:
            int: 删除数量
        """
        count = (
            self.db.query(PaperChunk)
            .filter(PaperChunk.paper_id == paper_id)
            .delete()
        )
        self.db.commit()
        return count

    def count_by_paper_id(self, paper_id: str) -> int:
        """
        统计论文的片段数量

        Args:
            paper_id: 论文 ID

        Returns:
            int: 片段数量
        """
        return (
            self.db.query(PaperChunk)
            .filter(PaperChunk.paper_id == paper_id)
            .count()
        )
