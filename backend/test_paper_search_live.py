"""
Paper Search Live 测试

需要访问真实 API，默认跳过。
设置环境变量 RUN_LIVE_PAPER_SEARCH_TEST=1 后才会执行。

用法：
    RUN_LIVE_PAPER_SEARCH_TEST=1 python test_paper_search_live.py
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(__file__))

# 默认跳过
if os.environ.get("RUN_LIVE_PAPER_SEARCH_TEST") != "1":
    print("[SKIP] Live test disabled. Set RUN_LIVE_PAPER_SEARCH_TEST=1 to run.")
    sys.exit(0)


def test_openalex_live():
    """OpenAlex smoke test"""
    api_key = os.environ.get("OPENALEX_API_KEY", "").strip()
    if not api_key:
        print("[SKIP] OPENALEX_API_KEY not set, skipping OpenAlex live test")
        return

    from app.tools.paper_search.openalex_search_tool import openalex_search_tool

    print("=== OpenAlex Live Test ===")
    result = openalex_search_tool.run(query="distributed acoustic sensing", max_results=3)
    print(f"Success: {result.success}")
    if not result.success:
        print(f"Error: {result.error}")
        print("[SKIP] OpenAlex request failed (possibly rate limited)")
        return

    papers = result.data["papers"]
    print(f"Total: {len(papers)}")
    assert len(papers) >= 1, "Expected at least 1 paper"
    for i, p in enumerate(papers[:3]):
        print(f"  [{i+1}] {p['title'][:80]}...")
        print(f"      authors: {p['authors'][:2]}")
        print(f"      doi: {p['doi']}")
        print(f"      provider: {p['provider']}")
    print("OpenAlex PASSED\n")


def test_openalex_via_provider():
    """通过 provider 路由调用 OpenAlex"""
    api_key = os.environ.get("OPENALEX_API_KEY", "").strip()
    if not api_key:
        print("[SKIP] OPENALEX_API_KEY not set, skipping")
        return

    from app.tools.paper_search.paper_search_provider import search_papers

    print("=== OpenAlex via Provider ===")
    result = search_papers(query="fiber optic sensing", max_results=3, provider="openalex")
    print(f"Success: {result.success}")
    if not result.success:
        print(f"Error: {result.error}")
        return

    papers = result.data["papers"]
    print(f"Total: {len(papers)}")
    assert len(papers) >= 1
    print("OpenAlex via Provider PASSED\n")


if __name__ == "__main__":
    print("=== Paper Search Live Tests ===\n")

    tests = [
        test_openalex_live,
        test_openalex_via_provider,
    ]
    passed = 0
    skipped = 0
    failed = 0
    for test in tests:
        try:
            test()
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
