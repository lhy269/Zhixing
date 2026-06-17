from backend.app.services.evidence_service import build_citation_map, build_evidence_pack


def test_build_evidence_pack_assigns_stable_evidence_ids():
    results = [
        {
            "chunk_id": "chunk-1",
            "source_id": "source-1",
            "version_id": "version-1",
            "source_title": "项目例会纪要",
            "section_title": "风险",
            "page_start": 1,
            "page_end": 1,
            "score": 0.82,
            "text": "数据标注存在延期风险。",
        },
        {
            "payload": {
                "chunk_id": "chunk-2",
                "source_id": "source-1",
                "version_id": "version-1",
                "source_title": "项目例会纪要",
                "section_title": "行动项",
                "page_start": 2,
            },
            "score": 0.72,
            "text": "张三负责补齐标注数据。",
        },
    ]

    pack = build_evidence_pack(
        query="项目风险是什么？",
        filters={"workspace_id": "default", "doc_type": "meeting_note"},
        results=results,
    )

    assert pack["query"] == "项目风险是什么？"
    assert pack["items"][0]["evidence_id"] == "E1"
    assert pack["items"][0]["chunk_id"] == "chunk-1"
    assert pack["items"][1]["evidence_id"] == "E2"
    assert pack["items"][1]["section_title"] == "行动项"


def test_build_citation_map_keeps_only_known_evidence_ids():
    evidence_pack = {"items": [{"evidence_id": "E1"}, {"evidence_id": "E2"}]}
    section_citations = {
        "risk": ["E1", "E9"],
        "actions": ["E2"],
    }

    citation_map = build_citation_map(section_citations, evidence_pack)

    assert citation_map == {"risk": ["E1"], "actions": ["E2"]}
