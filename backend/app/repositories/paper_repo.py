"""
Paper Repository

封装 Paper 的数据库读写操作。
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.paper import Paper
from ..schemas.paper_schema import PaperCreate, PaperUpdate


class PaperRepository:
    """论文仓库"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, data: PaperCreate, paper_id: str, workspace_id: str) -> Paper:
        """
        保存论文元数据

        Args:
            data: 论文数据
            paper_id: 论文 ID
            workspace_id: 工作区 ID

        Returns:
            Paper: 创建的论文
        """
        paper = Paper(
            id=paper_id,
            workspace_id=workspace_id,
            title=data.title,
            authors=data.authors,
            published_date=data.published_date,
            source=data.source,
            abstract=data.abstract,
            url=data.url,
            pdf_path=data.pdf_path,
            doi=data.doi,
            citation_count=data.citation_count,
            tags=data.tags,
            is_selected=data.is_selected,
            relevance=data.relevance,
        )
        self.db.add(paper)
        self.db.commit()
        self.db.refresh(paper)
        return paper

    def get_by_id(self, paper_id: str) -> Optional[Paper]:
        """
        根据 ID 查询论文

        Args:
            paper_id: 论文 ID

        Returns:
            Optional[Paper]: 论文或 None
        """
        return self.db.query(Paper).filter(Paper.id == paper_id).first()

    def get_by_workspace(
        self, workspace_id: str, skip: int = 0, limit: int = 100
    ) -> List[Paper]:
        """
        查询某个工作区下的文献列表

        Args:
            workspace_id: 工作区 ID
            skip: 跳过数量
            limit: 限制数量

        Returns:
            List[Paper]: 论文列表
        """
        return (
            self.db.query(Paper)
            .filter(Paper.workspace_id == workspace_id)
            .order_by(Paper.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def count_by_workspace(self, workspace_id: str) -> int:
        """
        统计某个工作区下的论文总数

        Args:
            workspace_id: 工作区 ID

        Returns:
            int: 论文总数
        """
        return (
            self.db.query(Paper)
            .filter(Paper.workspace_id == workspace_id)
            .count()
        )

    def update(self, paper: Paper, data: PaperUpdate) -> Paper:
        """
        更新论文

        Args:
            paper: 论文对象
            data: 更新数据

        Returns:
            Paper: 更新后的论文
        """
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(paper, key, value)
        self.db.commit()
        self.db.refresh(paper)
        return paper

    def delete(self, paper: Paper) -> None:
        """
        删除论文

        Args:
            paper: 论文对象
        """
        self.db.delete(paper)
        self.db.commit()
