"""
External Metadata Resolver

调用外部API解析论文元数据（arXiv、Semantic Scholar）。
"""

import httpx
import re
from typing import Dict, Any, Optional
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
            metadata = {}

            # 优先使用DOI查询
            if doi:
                metadata = self._resolve_by_doi(doi)

            # 如果DOI查询失败，使用标题查询
            if not metadata and title:
                metadata = self._resolve_by_title(title)

            if metadata:
                return ToolResult(
                    success=True,
                    data=metadata,
                    tool_name=self.name,
                )
            else:
                return ToolResult(
                    success=True,
                    data={},
                    tool_name=self.name,
                )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _resolve_by_doi(self, doi: str) -> Dict[str, Any]:
        """
        通过DOI解析元数据

        Args:
            doi: DOI

        Returns:
            Dict: 元数据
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
                date_parts = message.get("published-print", {}).get("date-parts", [[]])
                if date_parts and date_parts[0]:
                    parts = date_parts[0]
                    if len(parts) >= 3:
                        published_date = f"{parts[0]}-{parts[1]:02d}-{parts[2]:02d}"
                    elif len(parts) >= 2:
                        published_date = f"{parts[0]}-{parts[1]:02d}"
                    elif len(parts) >= 1:
                        published_date = str(parts[0])

                # 提取期刊/会议名称
                source = ""
                if "container-title" in message:
                    container = message["container-title"]
                    if isinstance(container, list):
                        source = container[0] if container else ""
                    else:
                        source = container

                return {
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
                        "evidence": "Crossref API",
                        "confidence": 0.90,
                    },
                    "source": {
                        "value": source,
                        "evidence": "Crossref API",
                        "confidence": 0.95,
                    },
                    "citation_count": {
                        "value": message.get("is-referenced-by-count"),
                        "evidence": "Crossref API",
                        "confidence": 0.90,
                    },
                }

        except Exception:
            pass

        return {}

    def _resolve_by_title(self, title: str) -> Dict[str, Any]:
        """
        通过标题解析元数据

        Args:
            title: 标题

        Returns:
            Dict: 元数据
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

                    return {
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
                            "evidence": "Semantic Scholar API",
                            "confidence": 0.85,
                        },
                        "source": {
                            "value": paper.get("venue", ""),
                            "evidence": "Semantic Scholar API",
                            "confidence": 0.85,
                        },
                        "citation_count": {
                            "value": paper.get("citationCount"),
                            "evidence": "Semantic Scholar API",
                            "confidence": 0.85,
                        },
                    }

        except Exception:
            pass

        return {}


# 创建全局实例
external_metadata_resolver_tool = ExternalMetadataResolverTool()
