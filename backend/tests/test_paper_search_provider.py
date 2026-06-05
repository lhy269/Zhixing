"""
Paper Search Provider 分发测试

验证 provider 路由逻辑，不访问真实 API。
"""

import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from app.tools.paper_search.paper_search_provider import search_papers
from app.schemas.paper_schema import PaperSearchRequest


# === 空关键词 ===

def test_empty_query_no_api_call():
    """空关键词应直接返回错误，不调用任何 API"""
    result = search_papers(query="", max_results=10, provider="openalex")
    assert not result.success
    assert "不能为空" in result.error


def test_blank_query_no_api_call():
    result = search_papers(query="   ", max_results=10, provider="arxiv")
    assert not result.success
    assert "不能为空" in result.error


# === Provider 未实现 ===

def test_crossref_not_implemented():
    result = search_papers(query="test", max_results=10, provider="crossref")
    assert not result.success
    assert "not implemented" in result.error.lower()
    assert "crossref" in result.error.lower()


def test_semantic_scholar_not_implemented():
    result = search_papers(query="test", max_results=10, provider="semantic_scholar")
    assert not result.success
    assert "not implemented" in result.error.lower()


# === 不支持的 provider ===

def test_unsupported_provider():
    result = search_papers(query="test", max_results=10, provider="unknown_source")
    assert not result.success
    assert "unsupported" in result.error.lower()


# === Schema 默认值 ===

def test_request_default_provider():
    req = PaperSearchRequest(query="test")
    assert req.provider == "openalex"


def test_request_arxiv_provider():
    req = PaperSearchRequest(query="test", provider="arxiv")
    assert req.provider == "arxiv"


# === arXiv 空关键词拦截 ===

def test_arxiv_empty_query():
    result = search_papers(query="", max_results=10, provider="arxiv")
    assert not result.success


if __name__ == "__main__":
    print("=== Paper Search Provider Tests ===\n")
    tests = [
        test_empty_query_no_api_call,
        test_blank_query_no_api_call,
        test_crossref_not_implemented,
        test_semantic_scholar_not_implemented,
        test_unsupported_provider,
        test_request_default_provider,
        test_request_arxiv_provider,
        test_arxiv_empty_query,
    ]
    passed = 0
    failed = 0
    for test in tests:
        try:
            test()
            print(f"[PASS] {test.__name__}")
            passed += 1
        except AssertionError as e:
            print(f"[FAIL] {test.__name__}: {e}")
            failed += 1
        except Exception as e:
            print(f"[ERROR] {test.__name__}: {type(e).__name__}: {e}")
            failed += 1

    print(f"\nResult: {passed} passed, {failed} failed, {passed + failed} total")
    if failed > 0:
        sys.exit(1)
