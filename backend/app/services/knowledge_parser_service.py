"""
Knowledge Parser Service

将不同类型的源文件（PDF、Markdown、文本）解析为纯文本。
复用已有的 document_to_markdown_tool 和 pdf_to_markdown_tool。
"""

import hashlib
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class KnowledgeParserService:
    """根据 source type 选择解析策略，返回纯文本和元数据。"""

    def parse(
        self,
        file_path: Optional[str] = None,
        text_content: Optional[str] = None,
        source_type: str = "generic",
        enable_multimodal: Optional[bool] = None,
    ) -> dict:
        """
        解析文件或文本内容，返回标准化的解析结果。

        Args:
            file_path: 文件路径（与 text_content 二选一）
            text_content: 直接传入的文本内容
            source_type: 知识源类型（paper/meeting_note/project_doc/policy_doc/generic）
            enable_multimodal: 是否启用多模态（图片描述）
                - None: 使用 settings.USE_MULTIMODAL 配置
                - False: 强制不调用 vision_client
                - True: 强制启用 vision_client

        Returns:
            {
                "text": str,              # 完整纯文本
                "content_hash": str,      # 内容 SHA-256 哈希
                "char_count": int,        # 字符数
                "metadata": dict,         # 解析出的元数据
                "parser_name": str,       # 使用的解析器名称
                "parser_version": str,    # 解析器版本
            }

        Raises:
            ValueError: 参数错误（两个都为空或文件不存在）
            Exception: 解析失败
        """
        if text_content is not None:
            return self._parse_text(text_content, source_type)

        if file_path is not None:
            return self._parse_file(file_path, source_type, enable_multimodal=enable_multimodal)

        raise ValueError("必须提供 file_path 或 text_content 之一")

    def _parse_text(self, text: str, source_type: str) -> dict:
        """解析直接传入的文本内容。"""
        if not text.strip():
            raise ValueError("文本内容不能为空")

        content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()

        return {
            "text": text,
            "content_hash": content_hash,
            "char_count": len(text),
            "metadata": {
                "source_type": source_type,
                "input_type": "text_content",
            },
            "parser_name": "text_reader",
            "parser_version": "1",
        }

    def _parse_file(self, file_path: str, source_type: str, enable_multimodal: Optional[bool] = None) -> dict:
        """解析文件，根据扩展名选择解析策略。"""
        path = Path(file_path)
        if not path.exists():
            raise ValueError(f"文件不存在: {file_path}")

        suffix = path.suffix.lower()

        if suffix == ".pdf":
            return self._parse_pdf(path, source_type, enable_multimodal=enable_multimodal)
        elif suffix in {".md", ".txt"}:
            return self._parse_markdown_or_text(path, source_type)
        elif suffix == ".docx":
            return self._parse_docx(path, source_type)
        else:
            raise ValueError(f"不支持的文件类型: {suffix}，支持: .pdf, .md, .txt, .docx")

    def _parse_pdf(self, path: Path, source_type: str, enable_multimodal: Optional[bool] = None) -> dict:
        """
        解析 PDF 文件，返回 page-aware 结构。

        使用 pdf_to_markdown_tool 获取 pages，然后用 pdf_markdown_cleaner 清洗。

        Args:
            path: PDF 文件路径
            source_type: 知识源类型
            enable_multimodal: 是否启用多模态（图片描述）
        """
        from ..tools.document.pdf_to_markdown import pdf_to_markdown_tool
        from ..tools.document.pdf_markdown_cleaner import pdf_markdown_cleaner

        result = pdf_to_markdown_tool.execute(pdf_path=str(path), enable_multimodal=enable_multimodal)
        if not result.success:
            raise Exception(f"PDF 解析失败: {result.error}")

        text = result.data.get("markdown", "")
        pages = result.data.get("pages", [])
        stats = result.data.get("stats", {})

        # 清洗 PDF markdown
        cleaned = pdf_markdown_cleaner.clean(pages)

        content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()

        return {
            "text": cleaned.get("body_markdown", text),
            "content_hash": content_hash,
            "char_count": len(text),
            "pages": cleaned.get("pages", pages),
            "metadata": {
                "source_type": source_type,
                "input_type": "pdf",
                "total_pages": stats.get("total_pages", 0),
                "body_block_count": cleaned.get("stats", {}).get("body_block_count", 0),
                "heading_count": cleaned.get("stats", {}).get("heading_count", 0),
                "table_block_count": cleaned.get("stats", {}).get("table_block_count", 0),
                "image_description_block_count": cleaned.get("stats", {}).get("image_description_block_count", 0),
                "reference_block_count": cleaned.get("stats", {}).get("reference_block_count", 0),
            },
            "parser_name": "pdf_to_markdown_structured",
            "parser_version": "2",
        }

    def _parse_markdown_or_text(self, path: Path, source_type: str) -> dict:
        """解析 Markdown 或纯文本文件。"""
        text = path.read_text(encoding="utf-8")
        content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()

        return {
            "text": text,
            "content_hash": content_hash,
            "char_count": len(text),
            "metadata": {
                "source_type": source_type,
                "input_type": "text_file",
                "file_name": path.name,
            },
            "parser_name": "text_reader",
            "parser_version": "1",
        }

    def _parse_docx(self, path: Path, source_type: str) -> dict:
        """解析 DOCX 文件。"""
        from ..tools.document.document_to_markdown import document_to_markdown_tool

        result = document_to_markdown_tool.execute(file_path=str(path))
        if not result.success:
            raise Exception(f"DOCX 解析失败: {result.error}")

        text = result.data.get("markdown", "")
        content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()

        return {
            "text": text,
            "content_hash": content_hash,
            "char_count": len(text),
            "metadata": {
                "source_type": source_type,
                "input_type": "docx",
                "file_name": path.name,
            },
            "parser_name": "document_to_markdown",
            "parser_version": "1",
        }


# 全局实例
knowledge_parser_service = KnowledgeParserService()
