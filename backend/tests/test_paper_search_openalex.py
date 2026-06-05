"""
OpenAlex 搜索 Mock 测试

不访问真实 OpenAlex API，使用本地 JSON fixture 验证解析逻辑。
"""

import sys
import os
import json

sys.path.insert(0, os.path.dirname(__file__))

from app.tools.paper_search.openalex_search_tool import (
    OpenAlexSearchTool,
    restore_openalex_abstract,
    _map_work_to_paper,
    _safe_get,
)

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


def load_fixture(filename: str) -> dict:
    path = os.path.join(FIXTURE_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# === abstract_inverted_index 还原 ===

def test_restore_abstract_normal():
    idx = {"This": [0], "is": [1], "a": [2], "test.": [3]}
    result = restore_openalex_abstract(idx)
    assert result == "This is a test."


def test_restore_abstract_multiple_positions():
    idx = {"the": [0, 5], "cat": [1], "sat": [2], "on": [3], "mat": [4]}
    result = restore_openalex_abstract(idx)
    assert result == "the cat sat on mat the"


def test_restore_abstract_none():
    assert restore_openalex_abstract(None) is None


def test_restore_abstract_empty():
    assert restore_openalex_abstract({}) is None


# === 字段映射 ===

def test_map_title():
    work = {"display_name": "Test Title"}
    assert _map_work_to_paper(work)["title"] == "Test Title"


def test_map_authors():
    work = {
        "authorships": [
            {"author": {"display_name": "Alice"}},
            {"author": {"display_name": "Bob"}},
        ]
    }
    assert _map_work_to_paper(work)["authors"] == ["Alice", "Bob"]


def test_map_authors_empty():
    assert _map_work_to_paper({})["authors"] == []


def test_map_doi():
    work = {"doi": "https://doi.org/10.1234/test"}
    assert _map_work_to_paper(work)["doi"] == "10.1234/test"


def test_map_doi_none():
    assert _map_work_to_paper({})["doi"] == ""


def test_map_url():
    work = {"primary_location": {"landing_page_url": "https://example.com"}}
    assert _map_work_to_paper(work)["url"] == "https://example.com"


def test_map_url_none():
    assert _map_work_to_paper({})["url"] == ""


def test_map_pdf_url():
    work = {"primary_location": {"pdf_url": "https://example.com/paper.pdf"}}
    assert _map_work_to_paper(work)["pdf_url"] == "https://example.com/paper.pdf"


def test_map_publication_date():
    work = {"publication_date": "2025-01-15"}
    assert _map_work_to_paper(work)["published_date"] == "2025-01-15"


def test_map_source():
    work = {"primary_location": {"source": {"display_name": "Nature"}}}
    assert _map_work_to_paper(work)["source"] == "Nature"


def test_map_source_none():
    assert _map_work_to_paper({})["source"] == ""


def test_map_citation_count():
    work = {"cited_by_count": 42}
    assert _map_work_to_paper(work)["citation_count"] == 42


def test_map_citation_count_default():
    assert _map_work_to_paper({})["citation_count"] == 0


def test_map_open_access():
    work = {"open_access": {"is_oa": True}}
    assert _map_work_to_paper(work)["open_access"] is True


def test_map_open_access_false():
    work = {"open_access": {"is_oa": False}}
    assert _map_work_to_paper(work)["open_access"] is False


def test_map_open_access_none():
    assert _map_work_to_paper({})["open_access"] is False


def test_map_tags():
    work = {
        "concepts": [
            {"display_name": "Physics"},
            {"display_name": "Optics"},
        ]
    }
    assert _map_work_to_paper(work)["tags"] == ["Physics", "Optics"]


def test_map_tags_empty():
    assert _map_work_to_paper({})["tags"] == []


def test_map_external_ids():
    work = {
        "id": "https://openalex.org/W123",
        "doi": "https://doi.org/10.1234/test",
    }
    ext = _map_work_to_paper(work)["external_ids"]
    assert ext["openalex"] == "https://openalex.org/W123"
    assert ext["doi"] == "10.1234/test"


def test_map_provider():
    assert _map_work_to_paper({})["provider"] == "openalex"


# === Fixture 解析 ===

def test_parse_fixture_count():
    data = load_fixture("openalex_sample_response.json")
    works = data["results"]
    assert len(works) == 3


def test_parse_fixture_first_paper():
    data = load_fixture("openalex_sample_response.json")
    paper = _map_work_to_paper(data["results"][0])
    assert paper["title"] == "Distributed Acoustic Sensing for Pipeline Monitoring: A Review"
    assert paper["authors"] == ["Alice Zhang", "Bob Li", "Charlie Wang"]
    assert paper["doi"] == "10.3390/s20143835"
    assert paper["published_date"] == "2020-07-14"
    assert paper["citation_count"] == 85
    assert paper["open_access"] is True
    assert paper["source"] == "Sensors"
    assert "distributed" in paper["abstract"].lower()
    assert paper["external_ids"]["openalex"] == "https://openalex.org/W2963446558"


def test_parse_fixture_second_paper_no_abstract():
    data = load_fixture("openalex_sample_response.json")
    paper = _map_work_to_paper(data["results"][1])
    assert paper["abstract"] is None
    assert paper["open_access"] is False
    assert not paper["pdf_url"]  # null in JSON → empty string


def test_parse_fixture_third_paper_no_doi():
    data = load_fixture("openalex_sample_response.json")
    paper = _map_work_to_paper(data["results"][2])
    assert paper["doi"] == ""
    assert paper["external_ids"].get("doi") is None
    assert paper["source"] == ""
    assert paper["tags"] == []


# === _safe_get ===

def test_safe_get_nested():
    obj = {"a": {"b": {"c": 42}}}
    assert _safe_get(obj, "a", "b", "c") == 42


def test_safe_get_missing():
    assert _safe_get({"a": 1}, "b") is None


def test_safe_get_none_obj():
    assert _safe_get(None, "a") is None


def test_safe_get_default():
    assert _safe_get({}, "a", default="fallback") == "fallback"


# === 空关键词拦截 ===

def test_empty_query_returns_error():
    tool = OpenAlexSearchTool()
    result = tool.execute(query="")
    assert not result.success
    assert "不能为空" in result.error


def test_blank_query_returns_error():
    tool = OpenAlexSearchTool()
    result = tool.execute(query="   ")
    assert not result.success
    assert "不能为空" in result.error


if __name__ == "__main__":
    print("=== OpenAlex Search Mock Tests ===\n")
    tests = [
        test_restore_abstract_normal,
        test_restore_abstract_multiple_positions,
        test_restore_abstract_none,
        test_restore_abstract_empty,
        test_map_title,
        test_map_authors,
        test_map_authors_empty,
        test_map_doi,
        test_map_doi_none,
        test_map_url,
        test_map_url_none,
        test_map_pdf_url,
        test_map_publication_date,
        test_map_source,
        test_map_source_none,
        test_map_citation_count,
        test_map_citation_count_default,
        test_map_open_access,
        test_map_open_access_false,
        test_map_open_access_none,
        test_map_tags,
        test_map_tags_empty,
        test_map_external_ids,
        test_map_provider,
        test_parse_fixture_count,
        test_parse_fixture_first_paper,
        test_parse_fixture_second_paper_no_abstract,
        test_parse_fixture_third_paper_no_doi,
        test_safe_get_nested,
        test_safe_get_missing,
        test_safe_get_none_obj,
        test_safe_get_default,
        test_empty_query_returns_error,
        test_blank_query_returns_error,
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
