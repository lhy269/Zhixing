"""Background tasks for knowledge ingestion and reindexing."""

import logging
from typing import Any, Dict, Optional

from app.core.celery_app import celery_app
from app.core.vector_store_factory import get_vector_store
from app.db.session import SessionLocal
from app.services.knowledge_ingestion_service import KnowledgeIngestionService
from app.services.progress_service import ProgressService

logger = logging.getLogger(__name__)


def _fail_task(task_id: str, error: Exception) -> Dict[str, Any]:
    message = str(error)
    ProgressService.update(task_id, status="failed", progress=100, message="Task failed", error=message)
    logger.exception("Knowledge task failed: %s", message)
    return {"success": False, "index_status": "failed", "error": message, "task_id": task_id}


@celery_app.task(name="knowledge.ingest")
def ingest_knowledge_task(
    task_id: str,
    workspace_id: str,
    source_type: str,
    title: str,
    file_path: Optional[str] = None,
    text_content: Optional[str] = None,
    origin: str = "upload",
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Parse, chunk, embed and index a knowledge source in the background."""
    ProgressService.update(task_id, status="running", progress=5, message="Starting ingestion")
    db = SessionLocal()
    try:
        service = KnowledgeIngestionService(db, get_vector_store())
        result = service.ingest(
            workspace_id=workspace_id,
            source_type=source_type,
            title=title,
            file_path=file_path,
            text_content=text_content,
            origin=origin,
            metadata=metadata or {},
            task_id=task_id,
        )
        status = "completed" if result.get("index_status") == "indexed" else "failed"
        ProgressService.update(
            task_id,
            status=status,
            progress=100,
            message="Ingestion complete" if status == "completed" else "Ingestion failed",
            error=result.get("error"),
            result=result,
        )
        return {"success": status == "completed", "task_id": task_id, **result}
    except Exception as exc:
        return _fail_task(task_id, exc)
    finally:
        db.close()


@celery_app.task(name="knowledge.reindex")
def reindex_knowledge_task(task_id: str, source_id: str) -> Dict[str, Any]:
    """Rebuild an existing knowledge source index in the background."""
    ProgressService.update(task_id, status="running", progress=5, message="Starting reindex")
    db = SessionLocal()
    try:
        service = KnowledgeIngestionService(db, get_vector_store())
        result = service.reindex(source_id=source_id, task_id=task_id)
        status = "completed" if result.get("index_status") == "indexed" else "failed"
        ProgressService.update(
            task_id,
            status=status,
            progress=100,
            message="Reindex complete" if status == "completed" else "Reindex failed",
            error=result.get("error"),
            result=result,
        )
        return {"success": status == "completed", "task_id": task_id, **result}
    except Exception as exc:
        return _fail_task(task_id, exc)
    finally:
        db.close()
