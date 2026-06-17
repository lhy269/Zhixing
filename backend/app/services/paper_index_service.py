"""
Paper Index Service (流式版)

论文索引服务，负责流式处理 PDF → markdown → chunks → DB → embedding。
不持有完整全文和全部 chunks。
"""

import gc
import uuid
import time
import logging
from typing import Dict, Any
from sqlalchemy.orm import Session
from ..repositories.paper_repo import PaperRepository
from ..repositories.paper_chunk_repo import PaperChunkRepository
from ..tools.document.pdf_index_estimator import pdf_index_estimator_tool
from ..tools.document.pdf_to_markdown import pdf_to_markdown_tool
from ..tools.document.pdf_chunker import pdf_chunker_tool
from ..tools.rag.chunk_embedder import chunk_embedder_tool
from ..core.exceptions import NotFoundException
from ..core.config import settings

logger = logging.getLogger(__name__)


class PaperIndexService:
    """论文索引服务（流式处理）"""

    def __init__(self, db: Session):
        self.paper_repo = PaperRepository(db)
        self.chunk_repo = PaperChunkRepository(db)

    def index_paper(self, paper_id: str) -> Dict[str, Any]:
        """
        索引论文（流式处理）

        流程：
        1. 预估 PDF 参数
        2. 流式读取 PDF 页面
        3. 按章节/段落切分
        4. 分批写入数据库
        5. 分批 embedding
        6. 分批写入向量库

        Args:
            paper_id: 论文 ID

        Returns:
            Dict: 索引结果

        Raises:
            NotFoundException: 论文不存在
        """
        start_time = time.time()

        # 1. 获取论文信息
        paper = self.paper_repo.get_by_id(paper_id)
        if not paper:
            raise NotFoundException("Paper", paper_id)

        pdf_path = paper.pdf_path
        if not pdf_path:
            return {
                "success": False,
                "error": "No PDF file found for this paper",
            }

        # 2. 预估 PDF 参数
        logger.info(f"开始预估 PDF: {pdf_path}")
        estimate_result = pdf_index_estimator_tool.run(pdf_path=pdf_path)

        if not estimate_result.success:
            return {
                "success": False,
                "error": f"PDF estimation failed: {estimate_result.error}",
            }

        estimate_data = estimate_result.data
        logger.info(
            f"PDF 预估结果: {estimate_data['page_count']} 页, "
            f"{estimate_data['file_size_mb']}MB, "
            f"预计 {estimate_data['estimated_chunks']} chunks"
        )

        # 检查文件大小
        if estimate_data["exceeds_threshold"]:
            warnings = estimate_data["warnings"]
            return {
                "success": False,
                "error": f"PDF 超过安全阈值: {'; '.join(warnings)}",
                "estimate": estimate_data,
            }

        # 3. 删除旧的 chunks
        logger.info(f"删除旧 chunks: paper_id={paper_id}")
        self.chunk_repo.delete_by_paper_id(paper_id)

        reset_result = chunk_embedder_tool.run(
            paper_id=paper_id,
            workspace_id=paper.workspace_id,
            chunks=[],
            reset_collection=True,
        )
        if not reset_result.success:
            return {
                "success": False,
                "error": f"Vector reset failed: {reset_result.error}",
            }

        # 4. 流式处理：PDF → chunks → DB → embedding
        total_chunks = 0
        batch_count = 0
        errors = []

        logger.info(f"开始流式索引: paper_id={paper_id}")

        # 使用 chunk_generator 分批获取 chunks
        for batch_chunks in pdf_chunker_tool.chunk_generator(
            paper_id=paper_id,
            pdf_path=pdf_path,
            chunk_size=settings.MAX_CHARS_PER_CHUNK,
            overlap=settings.CHUNK_OVERLAP_CHARS,
            batch_size=settings.CHUNK_BATCH_SIZE,
        ):
            batch_count += 1
            logger.info(f"处理批次 {batch_count}: {len(batch_chunks)} chunks")

            # 填充 paper_id
            for chunk in batch_chunks:
                chunk["paper_id"] = paper_id

            # 4.1 准备 chunks 数据
            chunks_data = []
            for chunk in batch_chunks:
                chunk_id = str(uuid.uuid4())
                chunks_data.append({
                    "id": chunk_id,
                    "paper_id": paper_id,
                    "workspace_id": paper.workspace_id,
                    "chunk_index": total_chunks + chunk["chunk_index"],
                    "section_title": chunk.get("section_title"),
                    "page_start": chunk.get("page_start"),
                    "page_end": chunk.get("page_end"),
                    "text": chunk["text"],
                    "token_count": chunk.get("token_count"),
                    "chroma_collection": "paper_chunks",
                    "chroma_document_id": f"{paper_id}_{total_chunks + chunk['chunk_index']}",
                    "embedding_model": "text-embedding-3-small",
                })

            # 4.2 写入数据库
            try:
                self.chunk_repo.create_batch(chunks_data)
                logger.debug(f"批次 {batch_count} 写入数据库成功")
            except Exception as e:
                error_msg = f"批次 {batch_count} 写入数据库失败: {e}"
                logger.error(error_msg)
                errors.append(error_msg)
                continue

            # 4.3 向量化并写入 ChromaDB
            try:
                embed_result = chunk_embedder_tool.run(
                    paper_id=paper_id,
                    workspace_id=paper.workspace_id,
                    chunks=batch_chunks,
                    reset_collection=False,
                )

                if not embed_result.success:
                    error_msg = f"批次 {batch_count} embedding 失败: {embed_result.error}"
                    logger.error(error_msg)
                    errors.append(error_msg)
                else:
                    logger.debug(f"批次 {batch_count} embedding 成功")
            except Exception as e:
                error_msg = f"批次 {batch_count} embedding 异常: {e}"
                logger.error(error_msg)
                errors.append(error_msg)

            total_chunks += len(batch_chunks)

            # 4.4 清理内存
            del chunks_data, batch_chunks
            gc.collect()

            # 检查是否超过最大 chunk 数
            if total_chunks >= settings.MAX_CHUNKS_PER_PAPER:
                logger.warning(f"达到最大 chunk 数限制 {settings.MAX_CHUNKS_PER_PAPER}，停止索引")
                break

        # 5. 计算耗时
        elapsed_time = time.time() - start_time

        # 6. 返回结果
        if errors:
            logger.warning(f"索引完成但有错误: {errors}")
            return {
                "success": True,
                "paper_id": paper_id,
                "chunks_indexed": total_chunks,
                "batch_count": batch_count,
                "elapsed_seconds": round(elapsed_time, 2),
                "warnings": errors,
                "tool_called": ["pdf_index_estimator", "pdf_to_markdown", "pdf_chunker", "chunk_embedder"],
            }

        logger.info(
            f"索引完成: {total_chunks} chunks, {batch_count} 批次, "
            f"耗时 {elapsed_time:.2f}s"
        )

        return {
            "success": True,
            "paper_id": paper_id,
            "chunks_indexed": total_chunks,
            "batch_count": batch_count,
            "elapsed_seconds": round(elapsed_time, 2),
            "tool_called": ["pdf_index_estimator", "pdf_to_markdown", "pdf_chunker", "chunk_embedder"],
        }

    def get_paper_chunks(self, paper_id: str):
        """
        获取论文的所有 chunks

        Args:
            paper_id: 论文 ID

        Returns:
            List[Dict]: chunks 列表
        """
        chunks = self.chunk_repo.get_by_paper_id(paper_id)
        return [
            {
                "id": chunk.id,
                "chunk_index": chunk.chunk_index,
                "section_title": chunk.section_title,
                "page_start": chunk.page_start,
                "page_end": chunk.page_end,
                "text": chunk.text,
                "token_count": chunk.token_count,
            }
            for chunk in chunks
        ]
