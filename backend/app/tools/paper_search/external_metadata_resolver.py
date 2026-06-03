"""
External Metadata Resolver

调用外部API解析论文元数据（Crossref、Semantic Scholar）。
"""

import httpx
import re
from typing import Dict, Any
from ..base import BaseTool, ToolResult


class ExternalMetadataResolverTool(BaseTool):
    """外部元数据解析工具"""

    name = "external_metadata_resolver"
    description = "调用外部API解析论文元数据"
    parameters = {
        "type": "object",
        "properties": {
            "doi": {
                "type": "string",
                "description": "论文DOI"
            },
            "title": {
                "type": "string",
                "description": "论文标题（用于搜索）"
            }
        },
        "required": []
    }

    def execute(self, doi: str = "", title: str = "") -> ToolResult:
        """
        执行外部元数据解析

        Args:
            doi: 论文DOI
            title: 论文标题

        Returns:
            ToolResult: 解析结果
        """
        try:
            # 优先使用DOI查询
            if doi:
                result = self._resolve_by_doi(doi)
                if result.get("status") == "success":
                    return ToolResult(
                        success=True,
                        data=result,
                        tool_name=self.name,
                    )

            # 如果DOI查询失败，使用标题查询
            if title:
                result = self._resolve_by_title(title)
                if result.get("status") == "success":
                    return ToolResult(
                        success=True,
                        data=result,
                        tool_name=self.name,
                    )

            # 所有查询都失败
            return ToolResult(
                success=True,
                data={
                    "status": "failed",
                    "provider": None,
                    "query": doi or title,
                    "error_type": "no_result",
                    "fallback_required": True,
                    "metadata": {},
                },
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=True,
                data={
                    "status": "error",
                    "provider": None,
                    "query": doi or title,
                    "error_type": "exception",
                    "error_message": str(e),
                    "fallback_required": True,
                    "metadata": {},
                },
                tool_name=self.name,
            )

    def _resolve_by_doi(self, doi: str) -> Dict[str, Any]:
        """
        通过DOI解析元数据

        Args:
            doi: DOI

        Returns:
            Dict: 解析结果
        """
        try:
            # 使用Crossref API
            url = f"https://api.crossref.org/works/{doi}"
            response = httpx.get(url, timeout=10)

            if response.status_code == 200:
                data = response.json()
                message = data.get("message", {})

                # 提取作者
                authors = []
                for author in message.get("author", []):
                    name = f"{author.get('given', '')} {author.get('family', '')}".strip()
                    if name:
                        authors.append(name)

                # 提取发布日期
                published_date = None
                published_date_type = None

                # 优先使用 published-online
                date_parts = message.get("published-online", {}).get("date-parts", [[]])
                if date_parts and date_parts[0]:
                    parts = date_parts[0]
                    published_date = self._format_date(parts)
                    published_date_type = "published_online"

                # 否则使用 published-print
                if not published_date:
                    date_parts = message.get("published-print", {}).get("date-parts", [[]])
                    if date_parts and date_parts[0]:
                        parts = date_parts[0]
                        published_date = self._format_date(parts)
                        published_date_type = "published_print"

                # 提取期刊/会议名称
                source = ""
                if "container-title" in message:
                    container = message["container-title"]
                    if isinstance(container, list):
                        source = container[0] if container else ""
                    else:
                        source = container

                # 提取引用数量
                citation_count = message.get("is-referenced-by-count")

                return {
                    "status": "success",
                    "provider": "crossref",
                    "query": doi,
                    "error_type": None,
                    "fallback_required": False,
                    "metadata": {
                        "title": {
                            "value": message.get("title", [""])[0] if message.get("title") else "",
                            "evidence": "Crossref API",
                            "confidence": 0.95,
                        },
                        "authors": {
                            "value": authors,
                            "evidence": "Crossref API",
                            "confidence": 0.95,
                        },
                        "doi": {
                            "value": doi,
                            "evidence": "Crossref API",
                            "confidence": 0.99,
                        },
                        "published_date": {
                            "value": published_date,
                            "date_type": published_date_type,
                            "evidence": "Crossref API",
                            "confidence": 0.90,
                        },
                        "source": {
                            "value": source,
                            "source_type": "journal",
                            "evidence": "Crossref API",
                            "confidence": 0.95,
                        },
                        "citation_count": {
                            "value": citation_count,
                            "citation_provider": "crossref",
                            "evidence": "Crossref API",
                            "confidence": 0.90,
                        },
                    },
                }

            return {
                "status": "failed",
                "provider": "crossref",
                "query": doi,
                "error_type": "http_error",
                "error_message": f"HTTP {response.status_code}",
                "fallback_required": True,
                "metadata": {},
            }

        except Exception as e:
            return {
                "status": "error",
                "provider": "crossref",
                "query": doi,
                "error_type": "exception",
                "error_message": str(e),
                "fallback_required": True,
                "metadata": {},
            }

    def _resolve_by_title(self, title: str) -> Dict[str, Any]:
        """
        通过标题解析元数据

        Args:
            title: 标题

        Returns:
            Dict: 解析结果
        """
        try:
            # 使用Semantic Scholar API
            url = "https://api.semanticscholar.org/graph/v1/paper/search"
            params = {
                "query": title,
                "limit": 1,
                "fields": "title,authors,year,citationCount,externalIds,venue",
            }

            response = httpx.get(url, params=params, timeout=10)

            if response.status_code == 200:
                data = response.json()
                papers = data.get("data", [])

                if papers:
                    paper = papers[0]

                    # 提取作者
                    authors = [author.get("name", "") for author in paper.get("authors", [])]

                    # 提取DOI
                    doi = paper.get("externalIds", {}).get("DOI", "")

                    # 提取发布日期
                    year = paper.get("year")
                    published_date = str(year) if year else None

                    # 提取引用数量
                    citation_count = paper.get("citationCount")

                    return {
                        "status": "success",
                        "provider": "semantic_scholar",
                        "query": title,
                        "error_type": None,
                        "fallback_required": False,
                        "metadata": {
                            "title": {
                                "value": paper.get("title", ""),
                                "evidence": "Semantic Scholar API",
                                "confidence": 0.90,
                            },
                            "authors": {
                                "value": authors,
                                "evidence": "Semantic Scholar API",
                                "confidence": 0.90,
                            },
                            "doi": {
                                "value": doi,
                                "evidence": "Semantic Scholar API",
                                "confidence": 0.85,
                            },
                            "published_date": {
                                "value": published_date,
                                "date_type": "year",
                                "evidence": "Semantic Scholar API",
                                "confidence": 0.85,
                            },
                            "source": {
                                "value": paper.get("venue", ""),
                                "source_type": "journal",
                                "evidence": "Semantic Scholar API",
                                "confidence": 0.85,
                            },
                            "citation_count": {
                                "value": citation_count,
                                "citation_provider": "semantic_scholar",
                                "evidence": "Semantic Scholar API",
                                "confidence": 0.85,
                            },
                        },
                    }

            return {
                "status": "failed",
                "provider": "semantic_scholar",
                "query": title,
                "error_type": "no_result",
                "fallback_required": True,
                "metadata": {},
            }

        except Exception as e:
            return {
                "status": "error",
                "provider": "semantic_scholar",
                "query": title,
                "error_type": "exception",
                "error_message": str(e),
                "fallback_required": True,
                "metadata": {},
            }

    def _format_date(self, parts: list) -> str:
        """
        格式化日期

        Args:
            parts: 日期部分列表

        Returns:
            str: 格式化后的日期
        """
        if len(parts) >= 3:
            return f"{parts[0]}-{parts[1]:02d}-{parts[2]:02d}"
        elif len(parts) >= 2:
            return f"{parts[0]}-{parts[1]:02d}"
        elif len(parts) >= 1:
            return str(parts[0])
        return None


# 创建全局实例
external_metadata_resolver_tool = ExternalMetadataResolverTool()
