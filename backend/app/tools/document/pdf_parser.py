"""
PDF 解析工具

从 PDF 文件中提取元数据和文本内容。
"""

import fitz  # PyMuPDF
from typing import Dict, Any
from pathlib import Path
from ..base import BaseTool, ToolResult


class PDFParserTool(BaseTool):
    """PDF 解析工具"""

    name = "pdf_parse_tool"
    description = "解析 PDF 文件，提取标题、作者、摘要等元数据"
    parameters = {
        "type": "object",
        "properties": {
            "pdf_path": {
                "type": "string",
                "description": "PDF 文件路径"
            }
        },
        "required": ["pdf_path"]
    }

    def execute(self, pdf_path: str) -> ToolResult:
        """
        执行 PDF 解析

        Args:
            pdf_path: PDF 文件路径

        Returns:
            ToolResult: 解析结果
        """
        try:
            doc = fitz.open(pdf_path)

            # 提取元数据
            metadata = doc.metadata
            page_count = len(doc)

            # 提取前几页文本（用于摘要提取）
            text_content = ""
            for page_num in range(min(3, page_count)):
                page = doc[page_num]
                text_content += page.get_text()

            # 提取标题（从元数据或第一页）
            title = metadata.get("title", "")
            if not title:
                title = self._extract_title_from_text(text_content)
            if not title:
                title = Path(pdf_path).stem

            # 提取作者
            authors = metadata.get("author", "")
            if authors:
                authors = [a.strip() for a in authors.split(",")]
            else:
                authors = self._extract_authors_from_text(text_content)

            # 提取摘要
            abstract = self._extract_abstract(text_content)

            # 提取发布日期
            published_date = metadata.get("creationDate", "")

            doc.close()

            return ToolResult(
                success=True,
                data={
                    "title": title,
                    "authors": authors,
                    "abstract": abstract,
                    "doi": metadata.get("doi", ""),
                    "published_date": published_date,
                    "page_count": page_count,
                },
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _extract_title_from_text(self, text: str) -> str:
        """
        从文本中提取标题

        Args:
            text: 文本内容

        Returns:
            str: 标题
        """
        lines = text.strip().split("\n")
        for line in lines:
            line = line.strip()
            if line and len(line) > 10 and len(line) < 200:
                # 过滤掉常见的非标题行
                skip_words = ["abstract", "introduction", "keywords", "http", "doi"]
                if not any(word in line.lower() for word in skip_words):
                    return line
        return ""

    def _extract_authors_from_text(self, text: str) -> list:
        """
        从文本中提取作者

        Args:
            text: 文本内容

        Returns:
            list: 作者列表
        """
        # 查找作者区域（通常在标题之后，摘要之前）
        lines = text.strip().split("\n")
        authors = []
        found_title = False

        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue

            # 跳过标题
            if not found_title and len(line) > 10:
                found_title = True
                continue

            # 查找作者（通常包含逗号分隔的人名）
            if found_title and "," in line and len(line) < 200:
                # 检查是否像作者列表
                parts = line.split(",")
                if len(parts) >= 2 and all(len(p.strip()) > 2 for p in parts):
                    authors = [p.strip() for p in parts]
                    break

        return authors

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

        # 提取摘要内容
        abstract_text = text[abstract_start:]

        # 查找摘要结束位置
        end_markers = ["introduction", "keywords", "1.", "i.", "1 "]
        end_pos = len(abstract_text)
        for marker in end_markers:
            pos = abstract_text.lower().find(marker, 10)
            if pos != -1 and pos < end_pos:
                end_pos = pos

        abstract = abstract_text[:end_pos].strip()

        # 清理摘要文本
        abstract = abstract.replace("Abstract", "").replace("ABSTRACT", "").strip()
        if abstract.startswith(":"):
            abstract = abstract[1:].strip()

        return abstract[:1000]


# 创建全局实例
pdf_parser_tool = PDFParserTool()
