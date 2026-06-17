from backend.app.models.knowledge_chunk import KnowledgeChunk
from backend.app.models.knowledge_source import KnowledgeSource
from backend.app.models.knowledge_source_version import KnowledgeSourceVersion
from backend.app.models.vector_index_record import VectorIndexRecord


def test_knowledge_models_construct_minimum_fields():
    source = KnowledgeSource(
        id="source-1",
        workspace_id="default",
        type="paper",
        title="Test Paper",
        origin="upload",
        status="pending",
        metadata_json={"doi": "10.000/test"},
    )
    version = KnowledgeSourceVersion(
        id="version-1",
        source_id="source-1",
        file_path="./uploads/test.pdf",
        content_hash="abc123",
        parser_name="pdf",
        parser_version="1",
        chunker_config_json={"chunk_size": 2400, "overlap": 400},
        embedding_model="text-embedding-3-small",
        index_status="pending",
        is_active=True,
    )
    chunk = KnowledgeChunk(
        id="chunk-1",
        workspace_id="default",
        source_id="source-1",
        version_id="version-1",
        chunk_index=0,
        text="This is a chunk.",
        metadata_json={"kind": "body"},
    )
    record = VectorIndexRecord(
        id="vector-1",
        chunk_id="chunk-1",
        workspace_id="default",
        source_id="source-1",
        version_id="version-1",
        collection_name="knowledge_chunks",
        point_id="version-1:0",
        vector_name="dense",
        embedding_model="text-embedding-3-small",
        status="active",
    )

    assert source.type == "paper"
    assert version.is_active is True
    assert chunk.chunk_index == 0
    assert record.point_id == "version-1:0"
