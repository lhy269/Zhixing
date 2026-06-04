"""
Paper Service

业务逻辑编排，调用 repository 完成业务。
"""

import uuid
import shutil
from typing import List, Dict, Any
from pathlib import Path
from sqlalchemy.orm import Session
from ..repositories.paper_repo import PaperRepository
from ..repositories.workspace_repo import WorkspaceRepository
from ..schemas.paper_schema import (
    PaperCreate,
    PaperUpdate,
    PaperResponse,
    PaperListResponse,
    PaperUploadResponse,
    PaperSearchResponse,
    PaperSearchResult,
)
from ..agents.tool_runner import agent
from ..core.config import settings
from ..core.exceptions import NotFoundException


class PaperService:
    """论文服务"""

    def __init__(self, db: Session):
        self.paper_repo = PaperRepository(db)
        self.workspace_repo = WorkspaceRepository(db)

    def create_paper(self, workspace_id: str, data: PaperCreate) -> PaperResponse:
        """
        保存论文元数据

        Args:
            workspace_id: 工作区 ID
            data: 论文数据

        Returns:
            PaperResponse: 创建的论文

        Raises:
            NotFoundException: 工作区不存在
        """
        # 检查工作区是否存在
        workspace = self.workspace_repo.get_by_id(workspace_id)
        if not workspace:
            raise NotFoundException("Workspace", workspace_id)

        paper_id = str(uuid.uuid4())
        paper = self.paper_repo.create(data, paper_id, workspace_id)
        return PaperResponse.model_validate(paper)

    def get_paper(self, paper_id: str) -> PaperResponse:
        """
        查询论文详情

        Args:
            paper_id: 论文 ID

        Returns:
            PaperResponse: 论文详情

        Raises:
            NotFoundException: 论文不存在
        """
        paper = self.paper_repo.get_by_id(paper_id)
        if not paper:
            raise NotFoundException("Paper", paper_id)
        return PaperResponse.model_validate(paper)

    def list_papers(
        self, workspace_id: str, skip: int = 0, limit: int = 100
    ) -> PaperListResponse:
        """
        查询某个工作区下的文献列表

        Args:
            workspace_id: 工作区 ID
            skip: 跳过数量
            limit: 限制数量

        Returns:
            PaperListResponse: 论文列表

        Raises:
            NotFoundException: 工作区不存在
        """
        # 检查工作区是否存在
        workspace = self.workspace_repo.get_by_id(workspace_id)
        if not workspace:
            raise NotFoundException("Workspace", workspace_id)

        papers = self.paper_repo.get_by_workspace(workspace_id, skip, limit)
        total = self.paper_repo.count_by_workspace(workspace_id)
        return PaperListResponse(
            total=total,
            items=[PaperResponse.model_validate(p) for p in papers],
        )

    def update_paper(self, paper_id: str, data: PaperUpdate) -> PaperResponse:
        """
        更新论文

        Args:
            paper_id: 论文 ID
            data: 更新数据

        Returns:
            PaperResponse: 更新后的论文

        Raises:
            NotFoundException: 论文不存在
        """
        paper = self.paper_repo.get_by_id(paper_id)
        if not paper:
            raise NotFoundException("Paper", paper_id)
        updated = self.paper_repo.update(paper, data)
        return PaperResponse.model_validate(updated)

    def delete_paper(self, paper_id: str) -> None:
        """
        删除论文

        Args:
            paper_id: 论文 ID

        Raises:
            NotFoundException: 论文不存在
        """
        paper = self.paper_repo.get_by_id(paper_id)
        if not paper:
            raise NotFoundException("Paper", paper_id)
        self.paper_repo.delete(paper)

    def upload_pdf(self, workspace_id: str, file_content: bytes, filename: str) -> PaperUploadResponse:
        """
        上传 PDF 并自动解析元数据

        Args:
            workspace_id: 工作区 ID
            file_content: PDF 文件内容
            filename: 文件名

        Returns:
            PaperUploadResponse: 创建的论文（包含 tool_called）

        Raises:
            NotFoundException: 工作区不存在
        """
        # 检查工作区是否存在
        workspace = self.workspace_repo.get_by_id(workspace_id)
        if not workspace:
            raise NotFoundException("Workspace", workspace_id)

        # 保存 PDF 文件
        pdf_dir = Path(settings.PDF_DIR)
        pdf_dir.mkdir(parents=True, exist_ok=True)

        # 生成唯一文件名
        file_id = str(uuid.uuid4())[:8]
        safe_filename = f"{file_id}_{filename}"
        pdf_path = pdf_dir / safe_filename

        with open(pdf_path, "wb") as f:
            f.write(file_content)

        # 通过 Agent 调度工具解析 PDF（使用新的pipeline）
        agent_result = agent.run_tool("paper_metadata_pipeline", pdf_path=str(pdf_path))

        # 从工具结果中提取数据
        parsed = agent_result.tool_results[0].get("data", {}) if agent_result.tool_results else {}

        # 创建论文数据
        paper_id = str(uuid.uuid4())

        # 处理 source 字段
        source = parsed.get("source", "")
        source_type = parsed.get("source_type", "")
        if not source or source == "local_pdf":
            source = ""  # 不使用 local_pdf 作为 source

        data = PaperCreate(
            title=parsed.get("title", filename),
            authors=parsed.get("authors", []),
            published_date=parsed.get("published_date"),
            source=source,
            abstract=parsed.get("abstract", ""),
            pdf_path=str(pdf_path),
            doi=parsed.get("doi", ""),
        )

        paper = self.paper_repo.create(data, paper_id, workspace_id)

        # 构建返回结果（包含 tool_called）
        return PaperUploadResponse(
            **PaperResponse.model_validate(paper).model_dump(),
            tool_called=agent_result.tool_called,
            tool_results=agent_result.tool_results,
        )

    def search_papers(
        self, query: str, max_results: int = 10, provider: str = "openalex"
    ) -> PaperSearchResponse:
        """
        统一论文搜索（支持多 provider）

        Args:
            query: 搜索关键词
            max_results: 最大返回数量
            provider: 搜索源（openalex / arxiv / crossref / semantic_scholar）

        Returns:
            PaperSearchResponse: 搜索结果

        Raises:
            ValidationException: 搜索关键词为空
        """
        from ..core.exceptions import ValidationException
        from ..tools.paper_search.paper_search_provider import search_papers as do_search

        # 验证输入
        if not query or not query.strip():
            raise ValidationException("搜索关键词不能为空")

        # 调用 provider 分发
        result = do_search(query=query, max_results=max_results, provider=provider)

        if not result.success:
            raise ValidationException(result.error or "搜索失败")

        # 提取数据
        papers_data = result.data.get("papers", [])

        # 转换为统一响应格式
        search_results = []
        for paper in papers_data:
            # 兼容 arXiv 旧格式（arxiv_id → external_ids）
            external_ids = paper.get("external_ids", {})
            if not external_ids and paper.get("arxiv_id"):
                external_ids = {"arxiv": paper["arxiv_id"]}
                if paper.get("doi"):
                    external_ids["doi"] = paper["doi"]

            search_results.append(PaperSearchResult(
                title=paper.get("title", ""),
                authors=paper.get("authors", []),
                abstract=paper.get("abstract"),
                doi=paper.get("doi"),
                url=paper.get("url"),
                pdf_url=paper.get("pdf_url"),
                published_date=paper.get("published_date"),
                source=paper.get("source"),
                citation_count=paper.get("citation_count"),
                open_access=paper.get("open_access"),
                tags=paper.get("tags", []),
                provider=paper.get("provider", provider),
                external_ids=external_ids,
            ))

        tool_name = f"{provider}_search"
        if provider == "openalex":
            tool_name = "openalex_search"
        elif provider == "arxiv":
            tool_name = "arxiv_search"

        return PaperSearchResponse(
            total=len(search_results),
            provider=provider,
            papers=search_results,
            tool_called=[tool_name],
        )
