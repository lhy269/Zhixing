"""
PDF Chunker (流式版)

按章节/段落边界优先切分，支持流式 yield chunk。
切片优先级：章节标题 > 段落边界 > 句子边界 > token 窗口
"""

import re
import gc
import logging
from typing import List, Dict, Any, Generator
from ..base import BaseTool, ToolResult
from ...core.config import settings

logger = logging.getLogger(__name__)

# 章节标题模式（用于段落内部检测）
# 使用更严格的匹配，避免误判
# 要求：1) 前面是行首或句号后 2) 后面是空格或破折号 3) 是完整的单词
SECTION_PATTERNS_INLINE = [
    # 标准章节标题（必须是完整的单词，后面是空格或破折号）
    r'(?:^|\.\s+)(?:Abstract|ABSTRACT)[\s\-—]',
    r'(?:^|\.\s+)(?:Introduction|INTRODUCTION)[\s\-—]',
    r'(?:^|\.\s+)(?:Related\s+Work|RELATED\s+WORK)[\s\-—]',
    r'(?:^|\.\s+)(?:Method|Methodology|METHODOLOGY)[\s\-—]',
    r'(?:^|\.\s+)(?:Experiments?|EXPERIMENTS?)[\s\-—]',
    r'(?:^|\.\s+)(?:Results?|RESULTS?)[\s\-—]',
    r'(?:^|\.\s+)(?:Ablation\s+Study|ABLATION\s+STUDY)[\s\-—]',
    r'(?:^|\.\s+)(?:Discussion|DISCUSSION)[\s\-—]',
    r'(?:^|\.\s+)(?:Conclusion|CONCLUSIONS?)[\s\-—]',
    r'(?:^|\.\s+)(?:References?|REFERENCES?)[\s\-—]',
    r'(?:^|\.\s+)(?:Acknowledgment|ACKNOWLEDGMENT)[\s\-—]',
    # 罗马数字编号的章节（如 "II. Method"）
    # 要求：前面是行首，后面是空格或破折号
    r'^[IVX]+\.\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*[\s\-—]',
]


class PDFChunkerTool(BaseTool):
    """PDF 文本切分工具（流式）"""

    name = "pdf_chunker"
    description = "将论文文本切分为带元数据的 chunks（流式处理）"
    parameters = {
        "type": "object",
        "properties": {
            "paper_id": {"type": "string", "description": "论文 ID"},
            "pdf_path": {"type": "string", "description": "PDF 文件路径"},
            "markdown": {"type": "string", "description": "Markdown 文本（可选）"},
            "chunk_size": {"type": "integer", "description": "chunk 大小（字符数）"},
            "overlap": {"type": "integer", "description": "重叠大小（字符数）"}
        },
        "required": ["paper_id"]
    }

    def execute(
        self,
        paper_id: str,
        pdf_path: str = None,
        markdown: str = None,
        chunk_size: int = None,
        overlap: int = None,
    ) -> ToolResult:
        """一次性执行（兼容旧接口）"""
        try:
            if chunk_size is None:
                chunk_size = settings.MAX_CHARS_PER_CHUNK
            if overlap is None:
                overlap = settings.CHUNK_OVERLAP_CHARS

            if markdown:
                chunks = list(self._split_markdown(markdown, chunk_size, overlap))
            elif pdf_path:
                chunks = list(self._split_pdf_streaming(pdf_path, chunk_size, overlap))
            else:
                return ToolResult(
                    success=False,
                    error="Either pdf_path or markdown must be provided",
                    tool_name=self.name,
                )

            return ToolResult(
                success=True,
                data={
                    "paper_id": paper_id,
                    "chunks": chunks,
                    "total_chunks": len(chunks),
                },
                tool_name=self.name,
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e), tool_name=self.name)

    def chunk_generator(
        self,
        paper_id: str,
        pdf_path: str = None,
        markdown: str = None,
        chunk_size: int = None,
        overlap: int = None,
        batch_size: int = None,
    ) -> Generator[List[Dict[str, Any]], None, None]:
        """
        分批生成 chunks 的生成器

        Args:
            paper_id: 论文 ID
            pdf_path: PDF 文件路径
            markdown: Markdown 文本
            chunk_size: chunk 大小
            overlap: 重叠大小
            batch_size: 每批 chunk 数量

        Yields:
            List[Dict]: 一批 chunks
        """
        if chunk_size is None:
            chunk_size = settings.MAX_CHARS_PER_CHUNK
        if overlap is None:
            overlap = settings.CHUNK_OVERLAP_CHARS
        if batch_size is None:
            batch_size = settings.CHUNK_BATCH_SIZE

        # 使用流式生成器
        if markdown:
            source_gen = self._split_markdown(markdown, chunk_size, overlap)
        elif pdf_path:
            source_gen = self._split_pdf_streaming(pdf_path, chunk_size, overlap)
        else:
            return

        batch = []
        for chunk in source_gen:
            batch.append(chunk)
            if len(batch) >= batch_size:
                yield batch
                batch = []
                gc.collect()

        if batch:
            yield batch

    def _split_pdf_streaming(
        self, pdf_path: str, chunk_size: int, overlap: int
    ) -> Generator[Dict[str, Any], None, None]:
        """
        流式逐页提取 PDF 文本，按章节/段落切分

        Args:
            pdf_path: PDF 文件路径
            chunk_size: chunk 大小
            overlap: 重叠大小

        Yields:
            Dict: chunk with metadata
        """
        from .pdf_to_markdown import pdf_to_markdown_tool

        chunk_index = 0

        # 使用 pdf_to_markdown 的流式生成器
        for page_data in pdf_to_markdown_tool.iter_pages(pdf_path):
            page_num = page_data["page_num"]
            page_text = page_data["text"]

            if not page_text.strip():
                continue

            # 按章节/段落切分当前页
            page_chunks = self._split_page_by_sections(
                page_text, chunk_size, overlap, page_num
            )

            for chunk in page_chunks:
                chunk["chunk_index"] = chunk_index
                chunk["paper_id"] = ""  # 由调用方填充
                chunk_index += 1

                if chunk_index > settings.MAX_CHUNKS_PER_PAPER:
                    logger.warning(f"达到最大 chunk 数限制 {settings.MAX_CHUNKS_PER_PAPER}")
                    return

                yield chunk

            # 释放内存
            del page_text, page_chunks
            if page_num % 5 == 0:
                gc.collect()

        logger.info(f"PDF 切分完成：共 {chunk_index} 个 chunks")

    def _split_page_by_sections(
        self, text: str, chunk_size: int, overlap: int, page_num: int
    ) -> List[Dict[str, Any]]:
        """
        按章节/段落边界切分单页文本

        优先级：章节标题 > 段落边界 > 句子边界 > token 窗口
        """
        chunks = []

        # 1. 将换行符替换为空格，合并为一个大文本
        text_clean = re.sub(r'\n', ' ', text)
        text_clean = re.sub(r'\s+', ' ', text_clean).strip()

        # 2. 如果文本长度小于 chunk_size，直接返回
        if len(text_clean) <= chunk_size:
            # 检测章节标题
            section_title = ""
            for pattern in SECTION_PATTERNS_INLINE:
                match = re.search(pattern, text_clean, re.IGNORECASE)
                if match:
                    section_title = match.group().strip()
                    break

            chunks.append({
                "text": text_clean,
                "page_start": page_num,
                "page_end": page_num,
                "section_title": section_title,
                "token_count": len(text_clean) // 4,
            })
            return chunks

        # 3. 在文本中查找章节标题的位置
        section_positions = []
        for pattern in SECTION_PATTERNS_INLINE:
            for match in re.finditer(pattern, text_clean, re.IGNORECASE):
                section_positions.append((match.start(), match.end(), match.group()))

        # 按位置排序
        section_positions.sort()

        # 4. 如果没有找到章节标题，直接按 chunk_size 切分
        if not section_positions:
            chunks.extend(
                self._split_long_text(
                    text_clean, chunk_size, overlap, page_num, ""
                )
            )
            return chunks

        # 5. 按章节标题切分
        current_pos = 0
        current_section = ""

        for start, end, title in section_positions:
            # 保存章节标题前的文本
            if start > current_pos:
                before_text = text_clean[current_pos:start].strip()
                if before_text:
                    chunks.extend(
                        self._split_long_text(
                            before_text, chunk_size, overlap, page_num, current_section
                        )
                    )

            # 清理章节标题（去掉前面的 . 和空格）
            current_section = title.strip()
            while current_section.startswith('. '):
                current_section = current_section[2:]
            current_pos = end

        # 处理最后一个章节的文本
        if current_pos < len(text_clean):
            last_text = text_clean[current_pos:].strip()
            if last_text:
                chunks.extend(
                    self._split_long_text(
                        last_text, chunk_size, overlap, page_num, current_section
                    )
                )

        return chunks

    def _detect_section_title(self, text: str) -> str:
        """检测章节标题"""
        first_line = text.split('\n')[0].strip()

        for pattern in SECTION_PATTERNS:
            if re.match(pattern, first_line, re.IGNORECASE):
                return first_line

        return ""

    def _split_long_text(
        self, text: str, chunk_size: int, overlap: int,
        page_num: int, section_title: str
    ) -> List[Dict[str, Any]]:
        """
        将长文本按 token 窗口切分
        """
        # 如果文本长度小于 chunk_size，直接返回
        if len(text) <= chunk_size:
            if len(text) >= 50:  # 过滤太短的 chunk
                return [{
                    "text": text,
                    "page_start": page_num,
                    "page_end": page_num,
                    "section_title": section_title,
                    "token_count": len(text) // 4,
                }]
            return []

        chunks = []
        start = 0
        text_len = len(text)

        while start < text_len:
            end = min(start + chunk_size, text_len)

            if end < text_len:
                # 尝试在句子边界切分
                boundary = text.rfind('. ', start, end)
                if boundary == -1:
                    boundary = text.rfind('\n', start, end)
                else:
                    boundary += 1  # 包含句号
                if boundary == -1 or boundary <= start:
                    boundary = end
                end = boundary

            chunk_text = text[start:end].strip()

            if chunk_text and len(chunk_text) >= 50:  # 过滤太短的 chunk
                chunks.append({
                    "text": chunk_text,
                    "page_start": page_num,
                    "page_end": page_num,
                    "section_title": section_title,
                    "token_count": len(chunk_text) // 4,  # 粗略估计
                })

            # 移动到下一个位置（确保前进）
            next_start = end - overlap
            if next_start <= start:
                next_start = start + chunk_size // 2  # 至少前进一半的 chunk_size
            start = next_start

            if start >= text_len:
                break

        return chunks

    def _split_markdown(
        self, markdown_text: str, chunk_size: int, overlap: int
    ) -> Generator[Dict[str, Any], None, None]:
        """按 Markdown 结构切分（生成器版本）"""
        sections = self._split_markdown_by_headers(markdown_text)

        chunk_index = 0
        for section in sections:
            section_title = section.get("title", "")
            section_text = section.get("text", "")

            if len(section_text) > chunk_size:
                sub_chunks = self._split_long_text(
                    section_text, chunk_size, overlap, 1, section_title
                )
                for sub_chunk in sub_chunks:
                    sub_chunk["chunk_index"] = chunk_index
                    chunk_index += 1
                    yield sub_chunk
            else:
                yield {
                    "chunk_index": chunk_index,
                    "text": section_text,
                    "page_start": 1,
                    "page_end": 1,
                    "section_title": section_title,
                    "token_count": len(section_text) // 4,
                }
                chunk_index += 1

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


# 创建全局实例
pdf_chunker_tool = PDFChunkerTool()
