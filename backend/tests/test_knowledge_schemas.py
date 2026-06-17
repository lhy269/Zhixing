from datetime import datetime

from backend.app.models.knowledge_chunk import KnowledgeChunk
from backend.app.models.knowledge_source import KnowledgeSource
from backend.app.models.knowledge_source_version import KnowledgeSourceVersion
from backend.app.schemas.knowledge_source_schema import (
    KnowledgeChunkResponse,
    KnowledgeSourceCreate,
    KnowledgeSourceResponse,
    KnowledgeSourceVersionResponse,
)


def test_knowledge_source_create_defaults():
    payload = KnowledgeSourceCreate(type="project_doc", title="项目方案")

    assert payload.origin == "upload"
    assert payload.metadata_json == {}


def test_knowledge_response_schemas_validate_orm_models():
    now = datetime(2026, 6, 7)
    source = KnowledgeSource(
        id="source-1",
        workspace_id="default",
        type="paper",
        title="论文",
        origin="upload",
        status="indexed",
        metadata_json={},
        created_at=now,
        updated_at=now,
    )
    version = KnowledgeSourceVersion(
        id="version-1",
        source_id="source-1",
        content_hash="hash-1",
        parser_name="pdf",
        parser_version="1",
        chunker_config_json={},
        embedding_model="text-embedding-3-small",
        index_status="indexed",
        is_active=True,
        created_at=now,
    )
    chunk = KnowledgeChunk(
        id="chunk-1",
        workspace_id="default",
        source_id="source-1",
        version_id="version-1",
        chunk_index=0,
        text="chunk text",
        metadata_json={},
        created_at=now,
    )

    assert KnowledgeSourceResponse.model_validate(source).id == "source-1"
    assert KnowledgeSourceVersionResponse.model_validate(version).is_active is True
    assert KnowledgeChunkResponse.model_validate(chunk).text == "chunk text"
