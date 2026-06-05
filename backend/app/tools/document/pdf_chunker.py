"""
PDF Chunker (内存安全版)

使用 pdfminer.six 逐页流式提取，内存占用极低。
"""

import re
import gc
from typing import List, Dict, Any
from ..base import BaseTool, ToolResult


class PDFChunkerTool(BaseTool):
    """PDF 文本切分工具（内存安全）"""

    name = "pdf_chunker"
    description = "将论文文本切分为带元数据的 chunks（内存安全）"
    parameters = {
        "type": "object",
        "properties": {
            "paper_id": {"type": "string", "description": "论文 ID"},
            "pdf_path": {"type": "string", "description": "PDF 文件路径"},
            "text": {"type": "string", "description": "论文全文文本（可选）"},
            "markdown": {"type": "string", "description": "Markdown 文本（可选）"},
            "chunk_size": {"type": "integer", "description": "chunk 大小，默认 800"},
            "overlap": {"type": "integer", "description": "重叠大小，默认 150"}
        },
        "required": ["paper_id"]
    }

    MAX_PAGES = 500

    def execute(
        self,
        paper_id: str,
        pdf_path: str = None,
        text: str = None,
        markdown: str = None,
        chunk_size: int = 800,
        overlap: int = 150,
    ) -> ToolResult:
        try:
            if markdown:
                chunks = self._split_markdown(markdown, chunk_size, overlap)
            elif pdf_path:
                chunks = self._split_pdf_streaming(pdf_path, chunk_size, overlap)
            elif text:
                chunks = self._split_text(text, chunk_size, overlap, 1, 1)
            else:
                return ToolResult(
                    success=False,
                    error="Either pdf_path, text, or markdown must be provided",
                    tool_name=self.name,
                )

            result_chunks = []
            for i, chunk in enumerate(chunks):
                if len(chunk["text"]) < 50:
                    continue
                result_chunks.append({
                    "chunk_index": i,
                    "text": chunk["text"],
                    "page_start": chunk.get("page_start"),
                    "page_end": chunk.get("page_end"),
                    "section_title": chunk.get("section_title", ""),
                    "token_count": len(chunk["text"]) // 4,
                })

            del chunks
            gc.collect()

            return ToolResult(
                success=True,
                data={
                    "paper_id": paper_id,
                    "chunks": result_chunks,
                    "total_chunks": len(result_chunks),
                },
                tool_name=self.name,
            )
        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _split_pdf_streaming(
        self, pdf_path: str, chunk_size: int, overlap: int
    ) -> List[Dict[str, Any]]:
        """
        流式逐页提取 PDF 文本（内存安全）
        使用 pdfminer.six 的高级 API
        """
        from pdfminer.high_level import extract_pages
        from pdfminer.layout import LTTextContainer, LTChar, LTAnno

        all_chunks = []
        page_num = 0

        # extract_pages 是生成器，逐页 yield，不会一次性加载
        for page_layout in extract_pages(pdf_path):
            page_num += 1

            if page_num > self.MAX_PAGES:
                break

            # 提取当前页文本
            page_text = ""
            for element in page_layout:
                if isinstance(element, LTTextContainer):
                    page_text += element.get_text()

            if not page_text.strip():
                continue

            # 检测章节标题
            section_title = self._detect_section_title(page_text)

            # 切分当前页
            page_chunks = self._split_text(
                page_text, chunk_size, overlap, page_num, page_num
            )
            for chunk in page_chunks:
                chunk["section_title"] = section_title

            all_chunks.extend(page_chunks)

            # 每5页清理一次
            if page_num % 5 == 0:
                gc.collect()

        return all_chunks

    def _detect_section_title(self, text: str) -> str:
        """检测章节标题"""
        for line in text.split('\n')[:10]:
            stripped = line.strip()
            if not stripped or len(stripped) > 100:
                continue
            if re.match(r'^\d+\.?\s+[A-Z]', stripped):
                return stripped
            if stripped in [
                'Abstract', 'ABSTRACT', 'Introduction', 'INTRODUCTION',
                'Conclusion', 'CONCLUSION', 'References', 'REFERENCES',
                'Method', 'METHOD', 'Results', 'RESULTS',
            ]:
                return stripped
        return ""

    def _split_markdown(
        self, markdown_text: str, chunk_size: int, overlap: int
    ) -> List[Dict[str, Any]]:
        """按 Markdown 结构切分"""
        chunks = []
        sections = self._split_markdown_by_headers(markdown_text)

        for section in sections:
            section_title = section.get("title", "")
            section_text = section.get("text", "")

            if len(section_text) > chunk_size:
                sub_chunks = self._split_text(
                    section_text, chunk_size, overlap, 1, 1
                )
                for sub_chunk in sub_chunks:
                    sub_chunk["section_title"] = section_title
                    chunks.append(sub_chunk)
            else:
                chunks.append({
                    "text": section_text,
                    "page_start": 1,
                    "page_end": 1,
                    "section_title": section_title,
                })
        return chunks

    def _split_markdown_by_headers(self, markdown_text: str) -> List[Dict[str, Any]]:
        """按 Markdown 标题切分"""
        sections = []
        current_section = {"title": "", "text": ""}

        for line in markdown_text.split('\n'):
            header_match = re.match(r'^(#{1,3})\s+(.+)$', line)
            if header_match:
                if current_section["text"].strip():
                    sections.append(current_section)
                current_section = {
                    "title": header_match.group(2).strip(),
                    "text": line + '\n',
                }
            else:
                current_section["text"] += line + '\n'

        if current_section["text"].strip():
            sections.append(current_section)
        return sections

    def _split_text(
        self, text: str, chunk_size: int, overlap: int,
        page_start: int, page_end: int
    ) -> List[Dict[str, Any]]:
        """按大小切分文本"""
        chunks = []
        start = 0

        while start < len(text):
            end = start + chunk_size
            if end < len(text):
                boundary = text.rfind('\n\n', start, end)
                if boundary == -1:
                    boundary = text.rfind('\n', start, end)
                if boundary == -1:
                    boundary = end
                end = boundary

            chunk_text = text[start:end].strip()
            if chunk_text:
                chunks.append({
                    "text": chunk_text,
                    "page_start": page_start,
                    "page_end": page_end,
                })
            start = end - overlap if end < len(text) else len(text)

        return chunks


# 创建全局实例
pdf_chunker_tool = PDFChunkerTool()
