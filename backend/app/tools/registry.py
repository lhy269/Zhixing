"""
Tool Registry

工具注册中心，管理所有工具。
"""

from typing import Dict, List, Optional
from .base import BaseTool, ToolResult


class ToolRegistry:
    """工具注册中心"""

    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """
        注册工具

        Args:
            tool: 工具实例
        """
        self._tools[tool.name] = tool

    def get_tool(self, name: str) -> Optional[BaseTool]:
        """
        获取工具

        Args:
            name: 工具名称

        Returns:
            Optional[BaseTool]: 工具实例或 None
        """
        return self._tools.get(name)

    def list_tools(self) -> List[Dict]:
        """
        列出所有工具

        Returns:
            List[Dict]: 工具 schema 列表
        """
        return [tool.to_schema() for tool in self._tools.values()]

    def execute_tool(self, name: str, **kwargs) -> ToolResult:
        """
        执行工具

        Args:
            name: 工具名称
            **kwargs: 工具参数

        Returns:
            ToolResult: 工具执行结果
        """
        tool = self.get_tool(name)
        if not tool:
            return ToolResult(
                success=False,
                error=f"Tool not found: {name}",
                tool_name=name,
            )
        return tool.run(**kwargs)


# 创建全局工具注册中心
tool_registry = ToolRegistry()

# 注册工具
from .document.pdf_parser import pdf_parser_tool
from .document.pdf_text_extractor import pdf_text_extractor_tool
from .document.first_page_metadata_extractor import first_page_metadata_extractor_tool
from .document.first_page_section_parser import first_page_section_parser_tool
from .document.doi_regex_extractor import doi_regex_extractor_tool
from .document.metadata_merge_tool import metadata_merge_tool
from .document.validation_tool import validation_tool
from .document.paper_metadata_pipeline import paper_metadata_pipeline_tool
from .document.field_extractors.title_extractor import title_extractor_tool
from .document.field_extractors.authors_extractor import authors_extractor_tool
from .document.field_extractors.abstract_extractor import abstract_extractor_tool
from .document.field_extractors.date_extractor import date_extractor_tool
from .document.field_extractors.source_extractor import source_extractor_tool
from .document.field_extractors.citation_extractor import citation_extractor_tool
from .document.field_extractors.tags_extractor import tags_extractor_tool
from .paper_search.external_metadata_resolver import external_metadata_resolver_tool
from .paper_search.arxiv_search_tool import arxiv_search_tool
from .paper_search.openalex_search_tool import openalex_search_tool
from .document.pdf_chunker import pdf_chunker_tool
from .document.pdf_to_markdown import pdf_to_markdown_tool
from .rag.chunk_embedder import chunk_embedder_tool
from .rag.rag_retriever import rag_retriever_tool
from .document.paper_note_extractor import paper_note_extractor_tool
from .document.paper_note_validator import paper_note_validator_tool

tool_registry.register(openalex_search_tool)
tool_registry.register(arxiv_search_tool)
tool_registry.register(pdf_parser_tool)
tool_registry.register(pdf_text_extractor_tool)
tool_registry.register(first_page_metadata_extractor_tool)
tool_registry.register(first_page_section_parser_tool)
tool_registry.register(doi_regex_extractor_tool)
tool_registry.register(metadata_merge_tool)
tool_registry.register(validation_tool)
tool_registry.register(paper_metadata_pipeline_tool)
tool_registry.register(title_extractor_tool)
tool_registry.register(authors_extractor_tool)
tool_registry.register(abstract_extractor_tool)
tool_registry.register(date_extractor_tool)
tool_registry.register(source_extractor_tool)
tool_registry.register(citation_extractor_tool)
tool_registry.register(tags_extractor_tool)
tool_registry.register(external_metadata_resolver_tool)
tool_registry.register(pdf_chunker_tool)
tool_registry.register(pdf_to_markdown_tool)
tool_registry.register(chunk_embedder_tool)
tool_registry.register(rag_retriever_tool)
tool_registry.register(paper_note_extractor_tool)
tool_registry.register(paper_note_validator_tool)
