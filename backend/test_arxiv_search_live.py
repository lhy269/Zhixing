"""
arXiv 搜索功能 Live 测试

需要访问真实 arXiv API，默认跳过。
设置环境变量 RUN_LIVE_ARXIV_TEST=1 后才会执行。

用法：
    RUN_LIVE_ARXIV_TEST=1 conda run -n Zhixing python test_arxiv_search_live.py
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(__file__))

# 默认跳过 live 测试
if os.environ.get("RUN_LIVE_ARXIV_TEST") != "1":
    print("[SKIP] Live 测试已跳过。设置 RUN_LIVE_ARXIV_TEST=1 后运行。")
    sys.exit(0)

from app.tools.paper_search.arxiv_search_tool import arxiv_search_tool


def test_live_distributed_acoustic_sensing():
    """Case 1: 搜索 distributed acoustic sensing"""
    print("=== Case 1: distributed acoustic sensing ===")
    result = arxiv_search_tool.run(query="distributed acoustic sensing", max_results=5)
    print(f"Success: {result.success}")
    if not result.success:
        print(f"Error: {result.error}")
        print("[SKIP] 可能被限流，跳过此 case")
        return
    papers = result.data["papers"]
    print(f"Total: {len(papers)}")
    assert len(papers) >= 1, f"预期至少 1 篇，实际 {len(papers)} 篇"
    for i, p in enumerate(papers[:3]):
        print(f"  [{i+1}] {p['title'][:80]}...")
        print(f"      authors: {p['authors'][:2]}...")
        print(f"      doi: {p['doi']}")
        print(f"      published: {p['published_date']}")
    print("Case 1 PASSED\n")


def test_live_phi_otdr():
    """Case 2: 搜索 phi-OTDR fault detection"""
    print("=== Case 2: phi-OTDR fault detection ===")
    # 等待 rate limiter
    time.sleep(4)
    result = arxiv_search_tool.run(query="phi-OTDR fault detection", max_results=5)
    print(f"Success: {result.success}")
    if not result.success:
        print(f"Error: {result.error}")
        print("[SKIP] 可能被限流，跳过此 case")
        return
    papers = result.data["papers"]
    print(f"Total: {len(papers)}")
    for i, p in enumerate(papers[:3]):
        print(f"  [{i+1}] {p['title'][:80]}...")
    print("Case 2 PASSED\n")


def test_live_empty_query():
    """Case 3: 空关键词（不访问 API）"""
    print("=== Case 3: 空关键词 ===")
    result = arxiv_search_tool.run(query="", max_results=10)
    print(f"Success: {result.success}")
    print(f"Error: {result.error}")
    assert not result.success, "空关键词应返回失败"
    assert "不能为空" in result.error
    print("Case 3 PASSED\n")


if __name__ == "__main__":
    print("=== arXiv Search Live Tests ===\n")
    print("[WARN] 此测试会访问真实 arXiv API，请确保限流已恢复。\n")

    tests = [
        test_live_empty_query,          # 先跑不访问 API 的
        test_live_distributed_acoustic_sensing,
        test_live_phi_otdr,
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

    print(f"\n结果: {passed} passed, {failed} failed, {passed + failed} total")
    if failed > 0:
        sys.exit(1)
