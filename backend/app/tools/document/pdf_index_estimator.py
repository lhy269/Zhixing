"""
PDF Index Estimator

预估 PDF 文件的页数、大小、预计 chunk 数，用于索引前的安全检查。
"""

import os
from typing import Dict, Any
from ..base import BaseTool, ToolResult
from ...core.config import settings


class PDFIndexEstimatorTool(BaseTool):
    """PDF 索引预估工具"""

    name = "pdf_index_estimator"
    description = "预估 PDF 文件的页数、大小、预计 chunk 数"
    parameters = {
        "type": "object",
        "properties": {
            "pdf_path": {"type": "string", "description": "PDF 文件路径"},
        },
        "required": ["pdf_path"]
    }

    def execute(self, pdf_path: str) -> ToolResult:
        """
        预估 PDF 索引参数

        Args:
            pdf_path: PDF 文件路径

        Returns:
            ToolResult: 包含预估信息
        """
        try:
            if not os.path.exists(pdf_path):
                return ToolResult(
                    success=False,
                    error=f"PDF file not found: {pdf_path}",
                    tool_name=self.name,
                )

            # 获取文件大小
            file_size_bytes = os.path.getsize(pdf_path)
            file_size_mb = file_size_bytes / (1024 * 1024)

            # 获取页数
            page_count = self._get_page_count(pdf_path)

            # 预估 chunk 数（假设每页约 500 字符，chunk_size=800）
            estimated_chars = page_count * 500
            estimated_chunks = max(1, estimated_chars // 800)

            # 检查是否超过阈值
            warnings = []
            if file_size_mb > settings.MAX_PDF_SIZE_MB:
                warnings.append(
                    f"文件大小 {file_size_mb:.1f}MB 超过阈值 {settings.MAX_PDF_SIZE_MB}MB"
                )
            if page_count > settings.MAX_PAGES_PER_INDEX:
                warnings.append(
                    f"页数 {page_count} 超过阈值 {settings.MAX_PAGES_PER_INDEX}"
                )
            if estimated_chunks > settings.MAX_CHUNKS_PER_PAPER:
                warnings.append(
                    f"预计 chunk 数 {estimated_chunks} 超过阈值 {settings.MAX_CHUNKS_PER_PAPER}"
                )

            return ToolResult(
                success=True,
                data={
                    "pdf_path": pdf_path,
                    "file_size_mb": round(file_size_mb, 2),
                    "page_count": page_count,
                    "estimated_chunks": estimated_chunks,
                    "warnings": warnings,
                    "exceeds_threshold": len(warnings) > 0,
                    "thresholds": {
                        "max_pdf_size_mb": settings.MAX_PDF_SIZE_MB,
                        "max_pages": settings.MAX_PAGES_PER_INDEX,
                        "max_chunks": settings.MAX_CHUNKS_PER_PAPER,
                    },
                },
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _get_page_count(self, pdf_path: str) -> int:
        """获取 PDF 页数"""
        try:
            from pdfminer.high_level import extract_pages
            count = 0
            for _ in extract_pages(pdf_path):
                count += 1
                if count > settings.MAX_PAGES_PER_INDEX:
                    break
            return count
        except Exception:
            return 0


# 创建全局实例
pdf_index_estimator_tool = PDFIndexEstimatorTool()
