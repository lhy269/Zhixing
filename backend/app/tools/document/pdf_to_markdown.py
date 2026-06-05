"""
PDF to Markdown Converter (内存安全版)

使用 pdfminer.six 逐页流式提取，内存占用极低。
"""

import os
import gc
import re
from typing import Dict, Any
from ..base import BaseTool, ToolResult


class PDFToMarkdownTool(BaseTool):
    """PDF 转 Markdown 工具（内存安全）"""

    name = "pdf_to_markdown"
    description = "将 PDF 转换为 Markdown 格式（内存安全）"
    parameters = {
        "type": "object",
        "properties": {
            "pdf_path": {"type": "string", "description": "PDF 文件路径"},
            "output_path": {"type": "string", "description": "输出路径（可选）"}
        },
        "required": ["pdf_path"]
    }

    MAX_PAGES = 500

    def execute(self, pdf_path: str, output_path: str = None) -> ToolResult:
        try:
            if not os.path.exists(pdf_path):
                return ToolResult(
                    success=False,
                    error=f"PDF file not found: {pdf_path}",
                    tool_name=self.name,
                )

            markdown_text, stats = self._convert_streaming(pdf_path)

            if output_path:
                os.makedirs(os.path.dirname(output_path), exist_ok=True)
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write(markdown_text)

            return ToolResult(
                success=True,
                data={"markdown": markdown_text, "output_path": output_path, "stats": stats},
                tool_name=self.name,
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e), tool_name=self.name)

    def _convert_streaming(self, pdf_path: str):
        """流式逐页转换（内存安全）"""
        from pdfminer.high_level import extract_pages
        from pdfminer.layout import LTTextContainer

        markdown_parts = []
        stats = {"pages_processed": 0, "total_chars": 0}

        for page_layout in extract_pages(pdf_path):
            page_num = stats["pages_processed"] + 1
            if page_num > self.MAX_PAGES:
                break

            page_text = ""
            for element in page_layout:
                if isinstance(element, LTTextContainer):
                    page_text += element.get_text()

            if page_text.strip():
                formatted = self._format_page(page_num, page_text)
                markdown_parts.append(formatted)
                stats["total_chars"] += len(page_text)

            stats["pages_processed"] = page_num

            if page_num % 5 == 0:
                gc.collect()

        return "\n\n".join(markdown_parts), stats

    def _format_page(self, page_num: int, text: str) -> str:
        """格式化单页为 Markdown"""
        lines = []
        for line in text.split('\n'):
            stripped = line.strip()
            if not stripped:
                continue
            if len(stripped) <= 100 and re.match(r'^\d+\.?\s+[A-Z]', stripped):
                lines.append(f"## {stripped}")
            elif stripped in ['Abstract', 'ABSTRACT', 'Introduction', 'INTRODUCTION',
                              'Conclusion', 'CONCLUSION', 'References', 'REFERENCES']:
                lines.append(f"# {stripped}")
            else:
                lines.append(stripped)
        return "\n".join(lines)


pdf_to_markdown_tool = PDFToMarkdownTool()
