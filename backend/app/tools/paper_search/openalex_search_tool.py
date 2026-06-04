"""
OpenAlex Search Tool

调用 OpenAlex API 搜索学术论文。
OpenAlex API 文档：https://docs.openalex.org/
"""

import os
import time
import threading
import subprocess
import json
import urllib.parse
from typing import List, Dict, Any, Optional
from ..base import BaseTool, ToolResult
from ...core.config import settings

# OpenAlex API 端点
OPENALEX_API_URL = "https://api.openalex.org/works"

# Rate limiter：请求间隔至少 1 秒
_rate_lock = threading.Lock()
_last_request_time: float = 0.0
RATE_LIMIT_INTERVAL = 1.0

# 查询缓存
_cache_lock = threading.Lock()
_cache: Dict[str, tuple] = {}
CACHE_TTL = 6 * 3600  # 6 小时


def restore_openalex_abstract(
    inverted_index: Optional[Dict[str, List[int]]],
) -> Optional[str]:
    """
    还原 OpenAlex 的 abstract_inverted_index 为普通文本

    Args:
        inverted_index: 倒排索引，如 {"word": [0, 5], "another": [1, 6]}

    Returns:
        还原后的摘要文本，或 None
    """
    if not inverted_index:
        return None

    positions = []
    for word, indexes in inverted_index.items():
        for index in indexes:
            positions.append((index, word))

    positions.sort(key=lambda x: x[0])
    return " ".join(word for _, word in positions)


def _rate_limit_wait() -> None:
    """全局 rate limiter"""
    global _last_request_time
    with _rate_lock:
        now = time.time()
        elapsed = now - _last_request_time
        if elapsed < RATE_LIMIT_INTERVAL:
            time.sleep(RATE_LIMIT_INTERVAL - elapsed)
        _last_request_time = time.time()


def _cache_get(key: str) -> Optional[List[Dict[str, Any]]]:
    """从缓存获取结果"""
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


def _safe_get(obj: Any, *keys: str, default: Any = None) -> Any:
    """安全嵌套取值"""
    current = obj
    for key in keys:
        if current is None:
            return default
        if isinstance(current, dict):
            current = current.get(key)
        else:
            return default
    return current if current is not None else default


def _map_work_to_paper(work: Dict[str, Any]) -> Dict[str, Any]:
    """
    将 OpenAlex work 映射为统一 PaperSearchResult 格式

    Args:
        work: OpenAlex work 对象

    Returns:
        统一格式的论文数据
    """
    # title
    title = _safe_get(work, "display_name", default="")

    # authors
    authorships = _safe_get(work, "authorships", default=[])
    authors = []
    for authorship in authorships:
        name = _safe_get(authorship, "author", "display_name")
        if name:
            authors.append(name)

    # abstract（从倒排索引还原）
    abstract = restore_openalex_abstract(
        _safe_get(work, "abstract_inverted_index")
    )

    # doi
    doi = _safe_get(work, "doi", default="")
    if doi and doi.startswith("https://doi.org/"):
        doi = doi[len("https://doi.org/"):]

    # url
    url = _safe_get(work, "primary_location", "landing_page_url", default="")

    # pdf_url
    pdf_url = _safe_get(work, "primary_location", "pdf_url", default="")

    # published_date
    published_date = _safe_get(work, "publication_date", default="")

    # source (journal name)
    source = _safe_get(
        work, "primary_location", "source", "display_name", default=""
    )

    # citation_count
    citation_count = _safe_get(work, "cited_by_count", default=0)

    # open_access
    open_access = _safe_get(work, "open_access", "is_oa", default=False)

    # tags (concepts)
    concepts = _safe_get(work, "concepts", default=[])
    tags = [
        c.get("display_name", "")
        for c in concepts
        if c.get("display_name")
    ]

    # external_ids
    external_ids: Dict[str, str] = {}
    openalex_id = _safe_get(work, "id", default="")
    if openalex_id:
        external_ids["openalex"] = openalex_id
    if doi:
        external_ids["doi"] = doi

    return {
        "title": title,
        "authors": authors,
        "abstract": abstract,
        "doi": doi,
        "url": url,
        "pdf_url": pdf_url,
        "published_date": published_date,
        "source": source,
        "citation_count": citation_count,
        "open_access": open_access,
        "tags": tags,
        "provider": "openalex",
        "external_ids": external_ids,
    }


class OpenAlexSearchTool(BaseTool):
    """OpenAlex 搜索工具"""

    name = "openalex_search"
    description = "搜索 OpenAlex 学术论文，返回标题、作者、摘要、DOI、URL 和发布日期"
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
        执行 OpenAlex 搜索

        Args:
            query: 搜索关键词
            max_results: 最大返回数量

        Returns:
            ToolResult: 搜索结果
        """
        # 校验关键词
        if not query or not query.strip():
            return ToolResult(
                success=False,
                error="搜索关键词不能为空",
                tool_name=self.name,
            )

        # 校验 API Key（优先从 settings 读取，fallback 到环境变量）
        api_key = (settings.OPENALEX_API_KEY or os.environ.get("OPENALEX_API_KEY", "")).strip()
        if not api_key:
            return ToolResult(
                success=False,
                error="OPENALEX_API_KEY is not configured.",
                tool_name=self.name,
            )

        max_results = min(max(max_results, 1), 50)
        query_clean = query.strip()

        # 检查缓存
        cache_key = f"openalex|{query_clean}|{max_results}"
        cached = _cache_get(cache_key)
        if cached is not None:
            return ToolResult(
                success=True,
                data={"total": len(cached), "papers": cached},
                tool_name=self.name,
            )

        try:
            papers = self._search_openalex(query_clean, max_results, api_key)
            _cache_set(cache_key, papers)
            return ToolResult(
                success=True,
                data={"total": len(papers), "papers": papers},
                tool_name=self.name,
            )
        except RateLimitError:
            return ToolResult(
                success=False,
                error="OpenAlex API rate limit exceeded. Please retry later.",
                tool_name=self.name,
            )
        except NetworkError as e:
            return ToolResult(
                success=False,
                error=f"Failed to connect to OpenAlex API: {e}",
                tool_name=self.name,
            )
        except Exception as e:
            return ToolResult(
                success=False,
                error=f"OpenAlex search failed: {e}",
                tool_name=self.name,
            )

    def _search_openalex(
        self, query: str, max_results: int, api_key: str
    ) -> List[Dict[str, Any]]:
        """
        调用 OpenAlex API 搜索

        Args:
            query: 搜索关键词
            max_results: 最大返回数量
            api_key: OpenAlex API Key

        Returns:
            论文列表

        Raises:
            RateLimitError: 限流
            NetworkError: 网络错误
        """
        contact_email = settings.CONTACT_EMAIL or os.environ.get("CONTACT_EMAIL", "lhy020699@gmail.com")

        params = urllib.parse.urlencode({
            "search": query,
            "per_page": max_results,
            "mailto": contact_email,
        })
        url = f"{OPENALEX_API_URL}?{params}"

        _rate_limit_wait()

        try:
            result = subprocess.run(
                [
                    "curl", "-sL",
                    "--max-time", "30",
                    "-H", f"Authorization: Bearer {api_key}",
                    "-H", "Accept: application/json",
                    url,
                ],
                capture_output=True,
                text=True,
                timeout=45,
            )
        except subprocess.TimeoutExpired:
            raise NetworkError("OpenAlex API request timeout (30s)")

        if result.returncode != 0:
            raise NetworkError(f"curl failed (exit {result.returncode})")

        body = result.stdout

        # 检查限流
        if "Rate limit exceeded" in body or "429" in body[:200]:
            raise RateLimitError("OpenAlex API rate limit exceeded")

        # 解析 JSON
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            raise NetworkError(f"Invalid JSON response from OpenAlex")

        # 检查 API 错误
        if "error" in data or "message" in data:
            error_msg = data.get("message", data.get("error", "Unknown error"))
            if "rate" in str(error_msg).lower():
                raise RateLimitError(str(error_msg))
            raise NetworkError(str(error_msg))

        # 提取结果
        results = data.get("results", [])
        papers = []
        for work in results:
            paper = _map_work_to_paper(work)
            if paper.get("title"):
                papers.append(paper)

        return papers


class RateLimitError(Exception):
    """OpenAlex 限流错误"""
    pass


class NetworkError(Exception):
    """OpenAlex 网络错误"""
    pass


# 全局实例
openalex_search_tool = OpenAlexSearchTool()
