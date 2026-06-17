"""
Knowledge Ingestion Service

编排解析 -> 分块 -> 写入 SQL -> 嵌入 -> 写入向量库的完整流程。
"""

import uuid
import logging
from typing import Optional, Dict, Any

from sqlalchemy.orm import Session

from ..repositories.knowledge_source_repo import (
    KnowledgeSourceRepository,
    KnowledgeSourceVersionRepository,
)
from ..repositories.knowledge_chunk_repo import KnowledgeChunkRepository
from .knowledge_parser_service import KnowledgeParserService
from .knowledge_chunking_service import KnowledgeChunkingService
from .vector_index_service import VectorIndexService

logger = logging.getLogger(__name__)


class KnowledgeIngestionService:
    """编排解析 -> 分块 -> 写入 SQL -> 嵌入 -> 写入向量库的完整流程。"""

    def __init__(self, db: Session, vector_store=None):
        """
        初始化入库服务。

        Args:
            db: 数据库会话
            vector_store: VectorStore 实现（默认使用 InMemoryVectorStore）
        """
        self.db = db
        self.source_repo = KnowledgeSourceRepository(db)
        self.version_repo = KnowledgeSourceVersionRepository(db)
        self.chunk_repo = KnowledgeChunkRepository(db)

        # 如果未提供 vector_store，使用 InMemoryVectorStore
        if vector_store is None:
            from ..tools.vector_store.in_memory_store import InMemoryVectorStore
            vector_store = InMemoryVectorStore()

        self.vector_store = vector_store
        self.parser_service = KnowledgeParserService()
        self.chunking_service = KnowledgeChunkingService()
        self.vector_index_service = VectorIndexService(vector_store, db)

    def ingest(
        self,
        workspace_id: str,
        source_type: str,
        title: str,
        file_path: Optional[str] = None,
        text_content: Optional[str] = None,
        origin: str = "upload",
        metadata: Optional[Dict[str, Any]] = None,
        enable_multimodal: Optional[bool] = None,
        task_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        执行完整的入库流程。

        Args:
            workspace_id: 工作区 ID
            source_type: 知识源类型（paper/meeting_note/project_doc/policy_doc）
            title: 知识源标题
            file_path: 文件路径（与 text_content 二选一）
            text_content: 直接传入的文本内容
            origin: 来源（upload/web/manual）
            metadata: 额外元数据
            enable_multimodal: 是否启用多模态（图片描述）
                - None: 使用 settings.USE_MULTIMODAL 配置
                - False: 强制不调用 vision_client
                - True: 强制启用 vision_client

        Returns:
            {
                "source_id": str,
                "version_id": str,
                "chunks_count": int,
                "index_status": str,
            }
        """
        logger.info(f"开始入库: workspace={workspace_id}, type={source_type}, title={title}")

        # 0. 创建进度任务
        import hashlib
        try:
            from .progress_service import ProgressService
            dedup_key = hashlib.md5((file_path or text_content or "").encode()).hexdigest()[:16]
            if ProgressService.is_duplicate(dedup_key, window_seconds=60):
                logger.warning(f"Duplicate ingestion detected for {dedup_key}")
            if task_id is None:
                task_id = ProgressService.create_task("knowledge_ingestion", {"title": title, "dedup_key": dedup_key})
            ProgressService.update(task_id, status="running", progress=5, message="Parsing document...")
        except Exception:
            pass  # Redis 不可用时静默降级

        # 1. 解析
        try:
            parse_result = self.parser_service.parse(
                file_path=file_path,
                text_content=text_content,
                source_type=source_type,
                enable_multimodal=enable_multimodal,
            )
        except Exception as e:
            logger.error(f"解析失败: {e}")
            return self._failed_result(None, None, 0, f"解析失败: {str(e)}", task_id)

        text = parse_result["text"]
        content_hash = parse_result["content_hash"]
        parser_name = parse_result["parser_name"]
        parser_version = parse_result["parser_version"]

        # 2. 创建 KnowledgeSource
        source_id = str(uuid.uuid4())
        source_data = {
            "id": source_id,
            "workspace_id": workspace_id,
            "type": source_type,
            "title": title,
            "origin": origin,
            "status": "parsing",
            "metadata_json": metadata or {},
        }
        self.source_repo.create(source_data)
        logger.info(f"创建 KnowledgeSource: {source_id}")

        # 3. 创建 KnowledgeSourceVersion
        version_id = str(uuid.uuid4())
        version_data = {
            "id": version_id,
            "source_id": source_id,
            "file_path": file_path,
            "content_hash": content_hash,
            "parser_name": parser_name,
            "parser_version": parser_version,
            "chunker_config_json": {
                "chunk_size": self.chunking_service.chunk.__defaults__[0] if self.chunking_service.chunk.__defaults__ else None,
                "overlap": self.chunking_service.chunk.__defaults__[1] if self.chunking_service.chunk.__defaults__ and len(self.chunking_service.chunk.__defaults__) > 1 else None,
            },
            "embedding_model": "text-embedding-3-small",
            "index_status": "pending",
            "is_active": True,
        }
        self.version_repo.create(version_data)
        logger.info(f"创建 KnowledgeSourceVersion: {version_id}")

        # 4. 分块
        try:
            # 检查是否有 page-aware 的页面数据
            pages = parse_result.get("pages")
            if pages and source_type == "paper":
                # 使用 page-aware 分块
                chunks = self.chunking_service.chunk_pages(pages=pages)
                logger.info(f"Page-aware 分块完成: {len(chunks)} 个 chunks")
            else:
                # 使用传统分块
                chunks = self.chunking_service.chunk(
                    text=text,
                    source_type=source_type,
                )
                logger.info(f"传统分块完成: {len(chunks)} 个 chunks")
        except Exception as e:
            logger.error(f"分块失败: {e}")
            self.version_repo.update_index_status(version_id, "failed", str(e))
            self.source_repo.update_status(source_id, "failed")
            return self._failed_result(source_id, version_id, 0, f"分块失败: {str(e)}", task_id)

        if not chunks:
            logger.warning("分块结果为空")
            self.version_repo.update_index_status(version_id, "failed", "分块结果为空")
            self.source_repo.update_status(source_id, "failed")
            return self._failed_result(source_id, version_id, 0, "分块结果为空", task_id)

        # 5. 批量创建 KnowledgeChunk（含 parent-child 关系）
        chunks_data = []
        section_parents: dict = {}

        for chunk in chunks:
            metadata_json = {
                "block_types": chunk.get("block_types", ["paragraph"]),
                "is_reference": chunk.get("is_reference", False),
                "is_figure_caption": chunk.get("is_figure_caption", False),
                "is_table": chunk.get("is_table", False),
                "contains_image_description": chunk.get("is_figure_caption", False),
                "contains_table": chunk.get("is_table", False),
                "section_path": chunk.get("section_path"),
                "source_parser": chunk.get("source_parser", "pdf_to_markdown_structured"),
            }

            chunk_id = f"{version_id}:{chunk['chunk_index']}"
            section_title = chunk.get("section_title")
            is_special = chunk.get("is_reference") or chunk.get("is_table") or chunk.get("is_figure_caption")
            parent_id = None
            if section_title and not is_special:
                if section_title not in section_parents:
                    section_parents[section_title] = chunk_id
                else:
                    parent_id = section_parents[section_title]

            chunks_data.append({
                "id": chunk_id,
                "workspace_id": workspace_id,
                "source_id": source_id,
                "version_id": version_id,
                "chunk_index": chunk["chunk_index"],
                "text": chunk["text"],
                "section_title": section_title,
                "page_start": chunk.get("page_start"),
                "page_end": chunk.get("page_end"),
                "token_count": chunk.get("token_count"),
                "parent_chunk_id": parent_id,
                "metadata_json": metadata_json,
            })

        try:
            self.chunk_repo.create_batch(chunks_data)
            logger.info(f"创建 {len(chunks_data)} 条 KnowledgeChunk (parents: {len(section_parents)})")
        except Exception as e:
            logger.error(f"KnowledgeChunk 创建失败: {e}")
            self.version_repo.update_index_status(version_id, "failed", str(e))
            self.source_repo.update_status(source_id, "failed")
            return self._failed_result(source_id, version_id, 0, f"KnowledgeChunk 创建失败: {str(e)}", task_id)

        # 6. 嵌入并写入向量库
        if task_id:
            try:
                from .progress_service import ProgressService
                ProgressService.update(task_id, progress=60, message="Embedding chunks...")
            except Exception:
                pass
        try:
            index_result = self.vector_index_service.index_chunks(
                chunks=chunks,
                version_id=version_id,
                source_id=source_id,
                workspace_id=workspace_id,
                source_title=title,
            )
            logger.info(f"向量索引完成: {index_result}")
        except Exception as e:
            logger.error(f"向量索引失败: {e}")
            self.version_repo.update_index_status(version_id, "failed", str(e))
            self.source_repo.update_status(source_id, "failed")
            return self._failed_result(source_id, version_id, len(chunks), f"向量索引失败: {str(e)}", task_id)

        # 7. 更新状态
        self.version_repo.update_index_status(version_id, "indexed")
        self.source_repo.set_current_version(source_id, version_id, "indexed")

        # 8. 为多文档路由创建 document summary
        try:
            from .document_routing_service import DocumentRoutingService
            doc_router = DocumentRoutingService(self.vector_store, self.db)
            doc_router.index_summary(
                source_id=source_id,
                workspace_id=workspace_id,
                source_type=source_type,
                title=title,
                text_preview=text[:500] if text else "",
                chunk_count=len(chunks),
            )
        except Exception as e:
            logger.warning(f"Document summary indexing skipped: {e}")

        if task_id:
            try:
                from .progress_service import ProgressService
                ProgressService.update(task_id, status="completed", progress=100,
                    message=f"Ingestion complete: {len(chunks)} chunks", result={"chunks_count": len(chunks)})
            except Exception:
                pass

        logger.info(f"入库完成: source={source_id}, version={version_id}, chunks={len(chunks)}")

        return {
            "source_id": source_id,
            "version_id": version_id,
            "chunks_count": len(chunks),
            "index_status": "indexed",
            "task_id": task_id,
            "metadata": parse_result.get("metadata", {}),
        }

    def _task_update(self, task_id: Optional[str], **kwargs):
        """Best-effort Redis progress update for sync and Celery ingestion paths."""
        if not task_id:
            return
        try:
            from .progress_service import ProgressService
            ProgressService.update(task_id, **kwargs)
        except Exception:
            pass

    def _failed_result(
        self,
        source_id: Optional[str],
        version_id: Optional[str],
        chunks_count: int,
        error: str,
        task_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        self._task_update(task_id, status="failed", progress=100, message="Ingestion failed", error=error)
        return {
            "source_id": source_id,
            "version_id": version_id,
            "chunks_count": chunks_count,
            "index_status": "failed",
            "error": error,
            "task_id": task_id,
        }

    def reindex(self, source_id: str, task_id: Optional[str] = None) -> Dict[str, Any]:
        """
        重新索引已有知识源。

        创建新版本，标记旧版本为 inactive。

        Args:
            source_id: 知识源 ID

        Returns:
            {
                "source_id": str,
                "version_id": str,
                "chunks_count": int,
                "index_status": str,
            }
        """
        # 1. 获取知识源
        source = self.source_repo.get_by_id(source_id)
        if not source:
            return {
                "source_id": source_id,
                "version_id": None,
                "chunks_count": 0,
                "index_status": "failed",
                "error": f"知识源不存在: {source_id}",
            }

        # 2. 获取当前活跃版本
        old_version = self.version_repo.get_active_by_source(source_id)
        if not old_version:
            return {
                "source_id": source_id,
                "version_id": None,
                "chunks_count": 0,
                "index_status": "failed",
                "error": f"知识源没有活跃版本: {source_id}",
            }

        # 3. 标记旧版本为 inactive
        self.version_repo.mark_inactive_by_source(source_id)

        # 4. 标记旧版本的向量为 inactive
        try:
            self.vector_index_service.deactivate_version(
                collection_name="knowledge_chunks",
                source_id=source_id,
                version_id=old_version.id,
            )
        except Exception as e:
            logger.warning(f"标记旧版本向量失败: {e}")

        # 5. 获取旧版本的 chunks 文本内容（用于重新入库）
        old_chunks = self.chunk_repo.get_by_version(old_version.id)
        if old_chunks:
            # 从旧 chunks 重建文本
            text_content = "\n\n".join([chunk.text for chunk in old_chunks])
            # 使用现有的 source_id 重新入库
            return self._reingest_existing_source(
                source=source,
                text_content=text_content,
                task_id=task_id,
            )
        elif old_version.file_path:
            # 使用旧版本的文件路径重新入库
            return self._reingest_existing_source(
                source=source,
                file_path=old_version.file_path,
                task_id=task_id,
            )
        else:
            return {
                "source_id": source_id,
                "version_id": None,
                "chunks_count": 0,
                "index_status": "failed",
                "error": "无法重新索引：没有旧 chunks 也没有文件路径",
            }

    def _reingest_existing_source(
        self,
        source,
        file_path: str = None,
        text_content: str = None,
        task_id: str = None,
    ) -> Dict[str, Any]:
        """
        重新入库现有的知识源（不创建新的 KnowledgeSource）。

        Args:
            source: 现有的 KnowledgeSource 对象
            file_path: 文件路径
            text_content: 文本内容

        Returns:
            {
                "source_id": str,
                "version_id": str,
                "chunks_count": int,
                "index_status": str,
            }
        """
        source_id = source.id
        workspace_id = source.workspace_id

        # 1. 解析
        try:
            parse_result = self.parser_service.parse(
                file_path=file_path,
                text_content=text_content,
                source_type=source.type,
            )
        except Exception as e:
            logger.error(f"解析失败: {e}")
            return {
                "source_id": source_id,
                "version_id": None,
                "chunks_count": 0,
                "index_status": "failed",
                "error": f"解析失败: {str(e)}",
            }

        text = parse_result["text"]
        content_hash = parse_result["content_hash"]
        parser_name = parse_result["parser_name"]
        parser_version = parse_result["parser_version"]

        # 2. 更新 KnowledgeSource 状态
        self.source_repo.update_status(source_id, "parsing")

        # 3. 创建新的 KnowledgeSourceVersion
        version_id = str(uuid.uuid4())
        version_data = {
            "id": version_id,
            "source_id": source_id,
            "file_path": file_path,
            "content_hash": content_hash,
            "parser_name": parser_name,
            "parser_version": parser_version,
            "chunker_config_json": {},
            "embedding_model": "text-embedding-3-small",
            "index_status": "pending",
            "is_active": True,
        }
        self.version_repo.create(version_data)
        logger.info(f"创建新版本: {version_id}")

        # 4. 分块
        try:
            # 检查是否有 page-aware 的页面数据
            pages = parse_result.get("pages")
            if pages and source.type == "paper":
                # 使用 page-aware 分块
                chunks = self.chunking_service.chunk_pages(pages=pages)
                logger.info(f"Page-aware 分块完成: {len(chunks)} 个 chunks")
            else:
                # 使用传统分块
                chunks = self.chunking_service.chunk(
                    text=text,
                    source_type=source.type,
                )
                logger.info(f"传统分块完成: {len(chunks)} 个 chunks")
        except Exception as e:
            logger.error(f"分块失败: {e}")
            self.version_repo.update_index_status(version_id, "failed", str(e))
            self.source_repo.update_status(source_id, "failed")
            return self._failed_result(source_id, version_id, 0, f"分块失败: {str(e)}", task_id)

        if not chunks:
            logger.warning("分块结果为空")
            self.version_repo.update_index_status(version_id, "failed", "分块结果为空")
            self.source_repo.update_status(source_id, "failed")
            return self._failed_result(source_id, version_id, 0, "分块结果为空", task_id)

        # 5. 批量创建 KnowledgeChunk（含 parent-child 关系）
        chunks_data = []
        section_parents: dict = {}

        for chunk in chunks:
            metadata_json = {
                "block_types": chunk.get("block_types", ["paragraph"]),
                "is_reference": chunk.get("is_reference", False),
                "is_figure_caption": chunk.get("is_figure_caption", False),
                "is_table": chunk.get("is_table", False),
                "contains_image_description": chunk.get("is_figure_caption", False),
                "contains_table": chunk.get("is_table", False),
                "section_path": chunk.get("section_path"),
                "source_parser": chunk.get("source_parser", "pdf_to_markdown_structured"),
            }

            chunk_id = f"{version_id}:{chunk['chunk_index']}"
            section_title = chunk.get("section_title")
            is_special = chunk.get("is_reference") or chunk.get("is_table") or chunk.get("is_figure_caption")
            parent_id = None
            if section_title and not is_special:
                if section_title not in section_parents:
                    section_parents[section_title] = chunk_id
                else:
                    parent_id = section_parents[section_title]

            chunks_data.append({
                "id": chunk_id,
                "workspace_id": workspace_id,
                "source_id": source_id,
                "version_id": version_id,
                "chunk_index": chunk["chunk_index"],
                "text": chunk["text"],
                "section_title": section_title,
                "page_start": chunk.get("page_start"),
                "page_end": chunk.get("page_end"),
                "token_count": chunk.get("token_count"),
                "parent_chunk_id": parent_id,
                "metadata_json": metadata_json,
            })

        try:
            self.chunk_repo.create_batch(chunks_data)
            logger.info(f"创建 {len(chunks_data)} 条 KnowledgeChunk (parents: {len(section_parents)})")
        except Exception as e:
            logger.error(f"KnowledgeChunk 创建失败: {e}")
            self.version_repo.update_index_status(version_id, "failed", str(e))
            self.source_repo.update_status(source_id, "failed")
            return self._failed_result(source_id, version_id, 0, f"KnowledgeChunk 创建失败: {str(e)}", task_id)

        # 6. 嵌入并写入向量库
        if task_id:
            try:
                from .progress_service import ProgressService
                ProgressService.update(task_id, progress=60, message="Embedding chunks...")
            except Exception:
                pass
        try:
            index_result = self.vector_index_service.index_chunks(
                chunks=chunks,
                version_id=version_id,
                source_id=source_id,
                workspace_id=workspace_id,
                source_title=source.title,
            )
            logger.info(f"向量索引完成: {index_result}")
        except Exception as e:
            logger.error(f"向量索引失败: {e}")
            self.version_repo.update_index_status(version_id, "failed", str(e))
            self.source_repo.update_status(source_id, "failed")
            return self._failed_result(source_id, version_id, len(chunks), f"向量索引失败: {str(e)}", task_id)

        # 7. 更新状态
        self.version_repo.update_index_status(version_id, "indexed")
        self.source_repo.set_current_version(source_id, version_id, "indexed")
        logger.info(f"重新入库完成: source={source_id}, version={version_id}, chunks={len(chunks)}")

        return {
            "source_id": source_id,
            "version_id": version_id,
            "chunks_count": len(chunks),
            "index_status": "indexed",
            "task_id": task_id,
        }


# 全局实例（需要在运行时注入 vector_store 和 db）
# knowledge_ingestion_service = KnowledgeIngestionService(db, vector_store)
