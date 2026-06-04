"""
PDF Chunker

将论文文本切分为带元数据的 chunks。
"""

import re
from typing import List, Dict, Any
from ..base import BaseTool, ToolResult


class PDFChunkerTool(BaseTool):
    """PDF 文本切分工具"""

    name = "pdf_chunker"
    description = "将论文文本切分为带元数据的 chunks"
    parameters = {
        "type": "object",
        "properties": {
            "paper_id": {
                "type": "string",
                "description": "论文 ID"
            },
            "text": {
                "type": "string",
                "description": "论文全文文本"
            },
            "chunk_size": {
                "type": "integer",
                "description": "chunk 大小（字符数），默认 2000"
            },
            "overlap": {
                "type": "integer",
                "description": "重叠大小（字符数），默认 200"
            }
        },
        "required": ["paper_id", "text"]
    }

    def execute(
        self,
        paper_id: str,
        text: str,
        chunk_size: int = 2000,
        overlap: int = 200,
    ) -> ToolResult:
        """
        执行文本切分

        Args:
            paper_id: 论文 ID
            text: 论文全文文本
            chunk_size: chunk 大小（字符数）
            overlap: 重叠大小（字符数）

        Returns:
            ToolResult: 切分结果
        """
        try:
            # 1. 检测章节标题
            sections = self._detect_sections(text)

            # 2. 按章节切分
            chunks = self._split_by_sections(text, sections, chunk_size, overlap)

            # 3. 为每个 chunk 添加元数据
            result_chunks = []
            for i, chunk in enumerate(chunks):
                result_chunks.append({
                    "chunk_index": i,
                    "text": chunk["text"],
                    "page_start": chunk.get("page_start"),
                    "page_end": chunk.get("page_end"),
                    "section_title": chunk.get("section_title"),
                    "token_count": self._estimate_tokens(chunk["text"]),
                })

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

    def _detect_sections(self, text: str) -> List[Dict[str, Any]]:
        """
        检测章节标题

        Args:
            text: 文本

        Returns:
            List[Dict]: 章节列表
        """
        sections = []

        # 匹配常见论文章节格式
        patterns = [
            r'^(\d+\.?\s+[A-Z][a-z]+.*?)$',  # 1. Introduction
            r'^(Abstract|ABSTRACT|A B S T R A C T)$',  # Abstract
            r'^(Introduction|INTRODUCTION)$',  # Introduction
            r'^(Conclusion|CONCLUSION|Conclusions|CONCLUSIONS)$',  # Conclusion
            r'^(References|REFERENCES|Bibliography)$',  # References
            r'^(Acknowledgment|ACKNOWLEDGMENT|Acknowledgment|ACKNOWLEDGMENT)$',  # Acknowledgment
        ]

        lines = text.split('\n')
        for i, line in enumerate(lines):
            line_stripped = line.strip()
            for pattern in patterns:
                if re.match(pattern, line_stripped, re.IGNORECASE):
                    sections.append({
                        "title": line_stripped,
                        "line_index": i,
                    })
                    break

        return sections

    def _split_by_sections(
        self,
        text: str,
        sections: List[Dict[str, Any]],
        chunk_size: int,
        overlap: int,
    ) -> List[Dict[str, Any]]:
        """
        按章节切分文本

        Args:
            text: 文本
            sections: 章节列表
            chunk_size: chunk 大小
            overlap: 重叠大小

        Returns:
            List[Dict]: chunks 列表
        """
        chunks = []
        lines = text.split('\n')

        if not sections:
            # 没有检测到章节，直接按大小切分
            return self._split_by_size(text, chunk_size, overlap)

        # 按章节切分
        for i, section in enumerate(sections):
            start_line = section["line_index"]
            end_line = sections[i + 1]["line_index"] if i + 1 < len(sections) else len(lines)

            section_text = '\n'.join(lines[start_line:end_line])
            section_title = section["title"]

            # 如果章节文本太长，进一步切分
            if len(section_text) > chunk_size * 1.5:
                sub_chunks = self._split_by_size(section_text, chunk_size, overlap)
                for sub_chunk in sub_chunks:
                    sub_chunk["section_title"] = section_title
                    chunks.append(sub_chunk)
            else:
                chunks.append({
                    "text": section_text,
                    "section_title": section_title,
                })

        return chunks

    def _split_by_size(
        self,
        text: str,
        chunk_size: int,
        overlap: int,
    ) -> List[Dict[str, Any]]:
        """
        按大小切分文本

        Args:
            text: 文本
            chunk_size: chunk 大小
            overlap: 重叠大小

        Returns:
            List[Dict]: chunks 列表
        """
        chunks = []
        start = 0

        while start < len(text):
            end = start + chunk_size

            # 如果不是最后一块，尝试在段落边界切分
            if end < len(text):
                # 查找最近的段落边界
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
                })

            # 移动到下一个 chunk
            start = end - overlap if end < len(text) else len(text)

        return chunks

    def _estimate_tokens(self, text: str) -> int:
        """
        估算 token 数量

        Args:
            text: 文本

        Returns:
            int: token 数量
        """
        # 简单估算：1 token ≈ 4 字符（英文）
        return len(text) // 4


# 创建全局实例
pdf_chunker_tool = PDFChunkerTool()
