"""Evidence pack helpers shared by QA, reports, and wiki refresh."""

from typing import Any, Dict, List


def build_evidence_pack(
    query: str,
    filters: Dict[str, Any],
    results: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Normalize retrieval results into stable citation-ready evidence items."""

    items = []
    for index, result in enumerate(results, 1):
        payload = result.get("payload") or result
        items.append(
            {
                "evidence_id": f"E{index}",
                "chunk_id": payload.get("chunk_id"),
                "source_id": payload.get("source_id"),
                "version_id": payload.get("version_id"),
                "source_title": payload.get("source_title"),
                "section_title": payload.get("section_title"),
                "page_start": payload.get("page_start"),
                "page_end": payload.get("page_end"),
                "score": result.get("score", payload.get("score", 0.0)),
                "text": result.get("text", payload.get("text", "")),
            }
        )

    return {
        "query": query,
        "filters": filters,
        "items": items,
        "total": len(items),
    }


def build_citation_map(
    section_citations: Dict[str, List[str]],
    evidence_pack: Dict[str, Any],
) -> Dict[str, List[str]]:
    """Keep only citation ids present in the evidence pack."""

    known_ids = {item["evidence_id"] for item in evidence_pack.get("items", [])}
    citation_map = {}
    for section_id, citation_ids in section_citations.items():
        valid_ids = [citation_id for citation_id in citation_ids if citation_id in known_ids]
        if valid_ids:
            citation_map[section_id] = valid_ids
    return citation_map

