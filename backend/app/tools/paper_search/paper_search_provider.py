"""
Paper Search Provider Router

根据 provider 参数分发到对应的搜索工具。
"""

from typing import Dict, Any
from ..base import ToolResult
from .openalex_search_tool import openalex_search_tool
from .arxiv_search_tool import arxiv_search_tool

# 已实现的 provider
_IMPLEMENTED_PROVIDERS = {
    "openalex": openalex_search_tool,
    "arxiv": arxiv_search_tool,
}

# 已知但未实现的 provider
_KNOWN_PROVIDERS = {"crossref", "semantic_scholar"}


def search_papers(query: str, max_results: int, provider: str) -> ToolResult:
    """
    根据 provider 分发搜索请求

    Args:
        query: 搜索关键词
        max_results: 最大返回数量
        provider: 搜索源（openalex / arxiv / crossref / semantic_scholar）

    Returns:
        ToolResult: 搜索结果
    """
    # 空关键词提前拦截
    if not query or not query.strip():
        return ToolResult(
            success=False,
            error="搜索关键词不能为空",
            tool_name=f"{provider}_search",
        )

    # 已实现的 provider
    if provider in _IMPLEMENTED_PROVIDERS:
        tool = _IMPLEMENTED_PROVIDERS[provider]
        return tool.execute(query=query, max_results=max_results)

    # 已知但未实现的 provider
    if provider in _KNOWN_PROVIDERS:
        return ToolResult(
            success=False,
            error=f"Provider {provider} is not implemented yet.",
            tool_name=f"{provider}_search",
        )

    # 未知 provider
    return ToolResult(
        success=False,
        error=f"Unsupported provider: {provider}",
        tool_name="paper_search",
    )
