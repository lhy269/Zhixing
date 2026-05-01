"""
PDF 解析工具

从 PDF 文件中提取元数据和文本内容。
"""

import fitz  # PyMuPDF
from typing import Dict, List, Optional
from pathlib import Path


class PDFParser:
    """PDF 解析器"""

    def __init__(self):
        pass

    def parse(self, pdf_path: str) -> Dict:
        """
        解析 PDF 文件，提取元数据和文本

        Args:
            pdf_path: PDF 文件路径

        Returns:
            Dict: 包含元数据和文本的字典
        """
        try:
            doc = fitz.open(pdf_path)

            # 提取元数据
            metadata = doc.metadata

            # 提取前几页文本（用于摘要提取）
            text_content = ""
            for page_num in range(min(3, len(doc))):
                page = doc[page_num]
                text_content += page.get_text()

            # 提取标题（从元数据或第一页）
            title = metadata.get("title", "")
            if not title:
                title = self._extract_title_from_text(text_content)

            # 提取作者
            authors = metadata.get("author", "")
            if authors:
                authors = [a.strip() for a in authors.split(",")]
            else:
                authors = []

            # 提取摘要
            abstract = self._extract_abstract(text_content)

            doc.close()

            return {
                "title": title,
                "authors": authors,
                "abstract": abstract,
                "doi": metadata.get("doi", ""),
                "page_count": len(doc),
            }

        except Exception as e:
            return {
                "title": Path(pdf_path).stem,
                "authors": [],
                "abstract": "",
                "doi": "",
                "page_count": 0,
                "error": str(e),
            }

    def _extract_title_from_text(self, text: str) -> str:
        """
        从文本中提取标题（通常是第一行非空文本）

        Args:
            text: 文本内容

        Returns:
            str: 标题
        """
        lines = text.strip().split("\n")
        for line in lines:
            line = line.strip()
            if line and len(line) > 5:  # 过滤太短的行
                return line[:200]  # 限制标题长度
        return ""

    def _extract_abstract(self, text: str) -> str:
        """
        从文本中提取摘要

        Args:
            text: 文本内容

        Returns:
            str: 摘要
        """
        text_lower = text.lower()

        # 查找 "abstract" 关键词
        abstract_start = text_lower.find("abstract")
        if abstract_start == -1:
            return ""

        # 提取摘要内容（从 "abstract" 到下一个章节）
        abstract_text = text[abstract_start:]

        # 查找摘要结束位置
        end_markers = ["introduction", "keywords", "1.", "i.", "1 "]
        end_pos = len(abstract_text)
        for marker in end_markers:
            pos = abstract_text.lower().find(marker, 10)  # 跳过 "abstract" 本身
            if pos != -1 and pos < end_pos:
                end_pos = pos

        abstract = abstract_text[:end_pos].strip()

        # 清理摘要文本
        abstract = abstract.replace("Abstract", "").replace("ABSTRACT", "").strip()
        if abstract.startswith(":"):
            abstract = abstract[1:].strip()

        return abstract[:1000]  # 限制摘要长度


# 创建全局实例
pdf_parser = PDFParser()
