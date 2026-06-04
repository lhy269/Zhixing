"""
arXiv Search Tool

调用 arXiv API 搜索学术论文，解析 XML 返回结构化元数据。
arXiv API 免费使用，无需 API Key。
API 文档：https://info.arxiv.org/help/api/user-manual.html
"""

import subprocess
import time
import threading
import urllib.parse
import xml.etree.ElementTree as ET
from typing import List, Dict, Any, Optional
from ..base import BaseTool, ToolResult

# arXiv API 命名空间
ARXIV_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}

# arXiv API 端点
ARXIV_API_URL = "https://export.arxiv.org/api/query"

# User-Agent（arXiv 建议提供联系方式）
USER_AGENT = "ZhixingPaperSearch/0.1 (mailto:lhy020699@gmail.com)"

# 全局 rate limiter：请求间隔至少 3.5 秒
_rate_lock = threading.Lock()
_last_request_time: float = 0.0
RATE_LIMIT_INTERVAL = 3.5

# 查询缓存：key = (query, max_results) → (timestamp, result)
_cache_lock = threading.Lock()
_cache: Dict[str, tuple] = {}
CACHE_TTL = 6 * 3600  # 6 小时


def _rate_limit_wait() -> None:
    """全局 rate limiter，确保两次请求间隔至少 3.5 秒"""
    global _last_request_time
    with _rate_lock:
        now = time.time()
        elapsed = now - _last_request_time
        if elapsed < RATE_LIMIT_INTERVAL:
            time.sleep(RATE_LIMIT_INTERVAL - elapsed)
        _last_request_time = time.time()


def _cache_get(key: str) -> Optional[List[Dict[str, Any]]]:
    """从缓存获取结果，过期返回 None"""
    with _cache_lock:
        if key in _cache:
            ts, data = _cache[key]
            if time.time() - ts < CACHE_TTL:
                return data
            del _cache[key]
    return None


def _cache_set(key: str, data: List[Dict[str, Any]]) -> None:
    """写入缓存"""
    with _cache_lock:
        _cache[key] = (time.time(), data)


class ArxivSearchTool(BaseTool):
    """arXiv 搜索工具"""

    name = "arxiv_search"
    description = "搜索 arXiv 学术论文，返回标题、作者、摘要、DOI、URL 和发布日期"
    parameters = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "搜索关键词",
            },
            "max_results": {
                "type": "integer",
                "description": "最大返回数量，默认 10",
                "default": 10,
            },
        },
        "required": ["query"],
    }

    def execute(self, query: str, max_results: int = 10) -> ToolResult:
        """
        执行 arXiv 搜索

        Args:
            query: 搜索关键词
            max_results: 最大返回数量

        Returns:
            ToolResult: 搜索结果
        """
        if not query or not query.strip():
            return ToolResult(
                success=False,
                error="搜索关键词不能为空",
                tool_name=self.name,
            )

        max_results = min(max(max_results, 1), 50)
        query_clean = query.strip()

        # 检查缓存
        cache_key = f"{query_clean}|{max_results}"
        cached = _cache_get(cache_key)
        if cached is not None:
            return ToolResult(
                success=True,
                data={"total": len(cached), "papers": cached},
                tool_name=self.name,
            )

        try:
            papers = self._search_arxiv(query_clean, max_results)
            # 写入缓存
            _cache_set(cache_key, papers)
            return ToolResult(
                success=True,
                data={"total": len(papers), "papers": papers},
                tool_name=self.name,
            )
        except RateLimitError as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )
        except Exception as e:
            return ToolResult(
                success=False,
                error=f"arXiv 搜索失败: {str(e)}",
                tool_name=self.name,
            )

    def _search_arxiv(self, query: str, max_results: int) -> List[Dict[str, Any]]:
        """
        调用 arXiv API 搜索论文

        使用 subprocess curl 避免 Python HTTP 库的 TLS 指纹问题。
        429 立即返回错误，不 retry。

        Args:
            query: 搜索关键词
            max_results: 最大返回数量

        Returns:
            List[Dict]: 论文列表

        Raises:
            RateLimitError: arXiv 返回 429 或 "Rate exceeded"
        """
        query_string = urllib.parse.urlencode({
            "search_query": f"all:{query}",
            "start": 0,
            "max_results": max_results,
        })
        url = f"{ARXIV_API_URL}?{query_string}"

        # 全局 rate limiter
        _rate_limit_wait()

        try:
            result = subprocess.run(
                [
                    "curl", "-sL",
                    "--max-time", "30",
                    "-H", f"User-Agent: {USER_AGENT}",
                    url,
                ],
                capture_output=True,
                text=True,
                timeout=45,
            )
        except subprocess.TimeoutExpired:
            raise Exception("arXiv API 请求超时（30秒）")

        if result.returncode != 0:
            raise Exception(f"curl 请求失败 (exit {result.returncode})")

        body = result.stdout

        # 429 / Rate exceeded：立即返回，不 retry
        if "Rate exceeded" in body or "< HTTP/1.1 429" in body:
            raise RateLimitError(
                "arXiv API 限流（429），请稍后再试。"
                "arXiv 要求每 3 秒最多 1 次请求。"
            )

        return self._parse_xml_response(body)

    def _parse_xml_response(self, xml_text: str) -> List[Dict[str, Any]]:
        """
        解析 arXiv API 的 XML 响应

        Args:
            xml_text: XML 文本

        Returns:
            List[Dict]: 解析后的论文列表
        """
        root = ET.fromstring(xml_text)
        papers = []

        for entry in root.findall("atom:entry", ARXIV_NS):
            paper = self._parse_entry(entry)
            if paper:
                papers.append(paper)

        return papers

    def _parse_entry(self, entry: ET.Element) -> Optional[Dict[str, Any]]:
        """
        解析单个论文条目

        Args:
            entry: XML 条目元素

        Returns:
            Dict: 解析后的论文数据
        """
        title = self._get_text(entry, "atom:title", ARXIV_NS)
        if not title:
            return None
        title = title.replace("\n", " ").strip()

        abstract = self._get_text(entry, "atom:summary", ARXIV_NS)
        if abstract:
            abstract = abstract.replace("\n", " ").strip()

        authors = []
        for author_elem in entry.findall("atom:author", ARXIV_NS):
            name = self._get_text(author_elem, "atom:name", ARXIV_NS)
            if name:
                authors.append(name.strip())

        url = ""
        pdf_url = ""
        for link_elem in entry.findall("atom:link", ARXIV_NS):
            link_type = link_elem.get("type", "")
            link_href = link_elem.get("href", "")
            if link_type == "text/html":
                url = link_href
            elif link_type == "application/pdf":
                pdf_url = link_href

        if not url:
            url = self._get_text(entry, "atom:id", ARXIV_NS) or ""

        published_date = self._get_text(entry, "atom:published", ARXIV_NS)
        if published_date:
            published_date = published_date[:10]

        doi_elem = entry.find("arxiv:doi", ARXIV_NS)
        doi = doi_elem.text.strip() if doi_elem is not None and doi_elem.text else ""

        arxiv_id = ""
        id_text = self._get_text(entry, "atom:id", ARXIV_NS)
        if id_text:
            arxiv_id = id_text.split("/abs/")[-1] if "/abs/" in id_text else ""

        return {
            "title": title,
            "authors": authors,
            "abstract": abstract,
            "doi": doi,
            "url": url,
            "pdf_url": pdf_url,
            "published_date": published_date,
            "source": "arxiv",
            "arxiv_id": arxiv_id,
        }

    @staticmethod
    def _get_text(
        element: ET.Element, path: str, namespaces: Dict[str, str]
    ) -> str:
        """
        安全获取 XML 元素文本

        Args:
            element: 父元素
            path: XPath 路径
            namespaces: 命名空间

        Returns:
            str: 元素文本，不存在返回空字符串
        """
        elem = element.find(path, namespaces)
        return elem.text if elem is not None and elem.text else ""


class RateLimitError(Exception):
    """arXiv API 限流错误"""
    pass


# 创建全局实例
arxiv_search_tool = ArxivSearchTool()
