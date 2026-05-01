"""
PDF Text Extractor

提取PDF文本和布局，处理乱码问题。
"""

import fitz  # PyMuPDF
import re
from typing import Dict, List, Any
from ..base import BaseTool, ToolResult


class PDFTextExtractorTool(BaseTool):
    """PDF文本提取工具"""

    name = "pdf_text_extractor"
    description = "提取PDF文本和布局，处理乱码问题"
    parameters = {
        "type": "object",
        "properties": {
            "pdf_path": {
                "type": "string",
                "description": "PDF文件路径"
            }
        },
        "required": ["pdf_path"]
    }

    def execute(self, pdf_path: str) -> ToolResult:
        """
        执行PDF文本提取

        Args:
            pdf_path: PDF文件路径

        Returns:
            ToolResult: 提取结果
        """
        try:
            doc = fitz.open(pdf_path)
            page_count = len(doc)

            # 提取每页文本
            pages = []
            for page_num in range(page_count):
                page = doc[page_num]
                text = page.get_text()

                # 清理乱码
                cleaned_text = self._clean_text(text)

                pages.append({
                    "page_num": page_num + 1,
                    "text": cleaned_text,
                    "raw_text": text,
                })

            # 提取首页文本（用于元数据提取）
            first_page_text = pages[0]["text"] if pages else ""

            # 提取元数据
            metadata = doc.metadata

            doc.close()

            return ToolResult(
                success=True,
                data={
                    "pages": pages,
                    "first_page_text": first_page_text,
                    "metadata": {
                        "title": metadata.get("title", ""),
                        "author": metadata.get("author", ""),
                        "subject": metadata.get("subject", ""),
                        "keywords": metadata.get("keywords", ""),
                        "creator": metadata.get("creator", ""),
                        "producer": metadata.get("producer", ""),
                        "creation_date": metadata.get("creationDate", ""),
                        "modification_date": metadata.get("modDate", ""),
                    },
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

    def _clean_text(self, text: str) -> str:
        """
        清理文本中的乱码

        Args:
            text: 原始文本

        Returns:
            str: 清理后的文本
        """
        # 处理HTML实体
        text = re.sub(r'&#x([0-9A-Fa-f]+);', lambda chr: chr(int(chr.group(1), 16)), text)

        # 处理Unicode替换字符
        text = text.replace('�', '')

        # 处理常见的特殊字符
        replacements = {
            'ϕ': 'φ',  # Greek phi
            'φ': 'φ',  # Greek phi variant
            '–': '-',  # En dash
            '—': '--', # Em dash
            '‘': "'",  # Left single quote
            '’': "'",  # Right single quote
            '“': '"',  # Left double quote
            '”': '"',  # Right double quote
            '…': '...', # Ellipsis
        }

        for old, new in replacements.items():
            text = text.replace(old, new)

        # 移除控制字符（保留换行符和制表符）
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)

        # 规范化空白字符（但保留换行符）
        # 将多个空格替换为单个空格
        text = re.sub(r'[^\S\n]+', ' ', text)

        # 移除行尾空格
        text = re.sub(r' +\n', '\n', text)

        # 移除多余的空行
        text = re.sub(r'\n{3,}', '\n\n', text)

        return text.strip()


# 创建全局实例
pdf_text_extractor_tool = PDFTextExtractorTool()
