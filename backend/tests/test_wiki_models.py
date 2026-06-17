from backend.app.models.wiki_item import WikiItem
from backend.app.models.wiki_page import WikiPage


def test_wiki_models_construct_with_evidence_links():
    page = WikiPage(
        id="wiki-page-1",
        workspace_id="default",
        page_type="risk_register",
        title="风险台账",
        status="active",
        summary="项目风险汇总。",
        metadata_json={"scope": "project"},
    )
    item = WikiItem(
        id="wiki-item-1",
        page_id="wiki-page-1",
        workspace_id="default",
        item_type="risk",
        title="数据标注进度滞后",
        content_json={"risk": "数据标注进度滞后", "status": "open"},
        source_ids_json=["source-1"],
        chunk_ids_json=["chunk-1"],
        confidence=0.8,
        status="active",
    )

    assert page.page_type == "risk_register"
    assert item.chunk_ids_json == ["chunk-1"]
    assert item.confidence == 0.8
