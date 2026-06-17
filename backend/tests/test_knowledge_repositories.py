from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.db.base import Base
from backend.app.models.workspace import Workspace
from backend.app.repositories.knowledge_chunk_repo import KnowledgeChunkRepository
from backend.app.repositories.knowledge_source_repo import (
    KnowledgeSourceRepository,
    KnowledgeSourceVersionRepository,
)
from backend.app.repositories.vector_index_record_repo import VectorIndexRecordRepository


def make_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id="default", name="默认工作区"))
    session.commit()
    return session


def test_knowledge_repositories_manage_source_version_chunks_and_vectors():
    db = make_db()
    source_repo = KnowledgeSourceRepository(db)
    version_repo = KnowledgeSourceVersionRepository(db)
    chunk_repo = KnowledgeChunkRepository(db)
    vector_repo = VectorIndexRecordRepository(db)

    source = source_repo.create(
        {
            "id": "source-1",
            "workspace_id": "default",
            "type": "meeting_note",
            "title": "项目例会纪要",
            "origin": "upload",
            "status": "pending",
            "metadata_json": {"meeting_date": "2026-06-07"},
        }
    )
    version = version_repo.create(
        {
            "id": "version-1",
            "source_id": source.id,
            "file_path": "./uploads/meeting.md",
            "content_hash": "hash-1",
            "parser_name": "markdown",
            "parser_version": "1",
            "chunker_config_json": {"strategy": "agenda"},
            "embedding_model": "text-embedding-3-small",
            "index_status": "indexed",
            "is_active": True,
        }
    )
    source_repo.set_current_version(source.id, version.id, status="indexed")

    chunks = chunk_repo.create_batch(
        [
            {
                "id": "chunk-1",
                "workspace_id": "default",
                "source_id": source.id,
                "version_id": version.id,
                "chunk_index": 0,
                "text": "行动项：张三负责数据标注。",
                "section_title": "行动项",
            },
            {
                "id": "chunk-2",
                "workspace_id": "default",
                "source_id": source.id,
                "version_id": version.id,
                "chunk_index": 1,
                "text": "风险：标注进度滞后。",
                "section_title": "风险",
            },
        ]
    )
    records = vector_repo.create_batch(
        [
            {
                "id": "vector-1",
                "chunk_id": chunks[0].id,
                "workspace_id": "default",
                "source_id": source.id,
                "version_id": version.id,
                "collection_name": "knowledge_chunks",
                "point_id": "version-1:0",
                "vector_name": "dense",
                "embedding_model": "text-embedding-3-small",
                "status": "active",
            },
            {
                "id": "vector-2",
                "chunk_id": chunks[1].id,
                "workspace_id": "default",
                "source_id": source.id,
                "version_id": version.id,
                "collection_name": "knowledge_chunks",
                "point_id": "version-1:1",
                "vector_name": "dense",
                "embedding_model": "text-embedding-3-small",
                "status": "active",
            },
        ]
    )

    active_version = version_repo.get_active_by_source(source.id)
    by_workspace = source_repo.get_by_workspace("default")
    by_version = chunk_repo.get_by_version(version.id)
    stale_count = vector_repo.mark_stale_by_version(version.id)

    assert source_repo.get_by_id(source.id).current_version_id == version.id
    assert active_version.id == version.id
    assert by_workspace[0].title == "项目例会纪要"
    assert [chunk.id for chunk in by_version] == ["chunk-1", "chunk-2"]
    assert len(records) == 2
    assert stale_count == 2
    assert {record.status for record in vector_repo.get_by_version(version.id)} == {"stale"}
