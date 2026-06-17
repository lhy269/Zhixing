"""
Knowledge Chunking Service

将纯文本切分为带元数据的 chunks。
复用 pdf_chunker_tool 中的分块逻辑。
"""

import re
import logging
from typing import List, Optional

from ..core.config import settings

logger = logging.getLogger(__name__)

# 章节标题模式（用于 Markdown 文本）
SECTION_PATTERNS = [
    r'^#{1,3}\s+(.+)$',  # Markdown 标题
    r'^\d+\.?\s+[A-Z].*$',  # 数字编号标题（如 "1. Introduction"）
    r'^\d+\.\d+\.?\s+[A-Z].*$',  # 子编号标题（如 "2.1 Data Collection"）
    r'^[IVX]+\.\s+[A-Z].*$',  # 罗马数字标题
    r'^第[一二三四五六七八九十\d]+[章回节]\s*.*$',  # 中文数字标题
    r'^[一二三四五六七八九十]+[、.]\s*.*$',  # 中文编号
    r'^[A-Z][A-Z\s]{5,}$',  # 全大写标题（如 "ABSTRACT", "INTRODUCTION"）
    r'^\d+\)\s+[A-Z].*$',  # 括号编号（如 "1) Data Preprocessing"）
    r'^Fig\.\s+\d+.*$',  # 图片标题
    r'^Table\s+\d+.*$',  # 表格标题
    r'^REFERENCES$',  # 参考文献
    r'^ACKNOWLEDGMENT$',  # 致谢
    r'^CONCLUSION$',  # 结论
    r'^ABSTRACT$',  # 摘要
    r'^INTRODUCTION$',  # 引言
    r'^METHODOLOGY$',  # 方法
    r'^RESULTS$',  # 结果
    r'^DISCUSSION$',  # 讨论
]

# 论文章节关键词
PAPER_SECTION_KEYWORDS = [
    'abstract', 'introduction', 'related work', 'methodology', 'method',
    'experiment', 'results', 'discussion', 'conclusion', 'references',
    'acknowledgment', 'acknowledgement', 'appendix',
]

# ===== 中文工作文档标题模式（周报/项目文档/会议纪要） =====
CN_WORK_HEADINGS = [
    # 精确匹配：这些短语作为独立行时通常是标题
    "本周计划", "本周工作", "工作进展", "执行情况",
    "问题与风险", "存在问题", "遇到的问题",
    "下周计划", "下一步计划", "后续计划", "后续工作",
    "总结", "小结", "会议纪要", "讨论事项",
    "实验进展", "实验内容", "实验方案",
    "调研内容", "调研进展", "调研结论",
    "项目进展", "项目状态", "项目风险",
    "任务进展", "完成情况", "待办事项",
    "数据采集", "数据处理", "数据标注",
    "模型训练", "算法优化", "模型评估",
    "文献调研", "论文阅读", "资料整理",
]

# 中文编号前缀模式（保守：只匹配短行中的编号）
CN_NUMBER_PREFIX = re.compile(
    r'^[（(]?'
    r'(?:[一二三四五六七八九十]{1,3}|[1-9]\d{0,1})'
    r'[、.)）]'
)

# Chunk Profile 配置
CHUNK_PROFILES = {
    "paper": {
        "chunk_size": 1800,
        "overlap": 250,
        "strategy": "page_heading_block",
        "min_chunk_chars": 100,
    },
    "project_doc": {
        "chunk_size": 850,
        "overlap": 120,
        "strategy": "heading_first",
        "min_chunk_chars": 50,
    },
    "meeting_note": {
        "chunk_size": 850,
        "overlap": 120,
        "strategy": "heading_first",
        "min_chunk_chars": 50,
    },
    "weekly_report": {
        "chunk_size": 850,
        "overlap": 120,
        "strategy": "heading_first",
        "min_chunk_chars": 50,
    },
    "generic": {
        "chunk_size": 1400,
        "overlap": 200,
        "strategy": "paragraph_first",
        "min_chunk_chars": 80,
    },
}


def _get_chunk_profile(source_type: str) -> dict:
    """根据 source_type 返回 chunk profile。"""
    return CHUNK_PROFILES.get(source_type, CHUNK_PROFILES["generic"])


class KnowledgeChunkingService:
    """将文本切分为 chunks，返回统一格式的 chunk 列表。"""

    def _get_chunk_profile(self, source_type: str) -> dict:
        """返回 source_type 对应的 chunk profile。"""
        return CHUNK_PROFILES.get(source_type, CHUNK_PROFILES["generic"])

    def chunk(
        self,
        text: str,
        chunk_size: Optional[int] = None,
        overlap: Optional[int] = None,
        source_type: str = "generic",
    ) -> List[dict]:
        """
        将文本切分为 chunks。

        Args:
            text: 待切分的文本
            chunk_size: chunk 大小（字符数），显式传入优先，否则从 profile 读取
            overlap: 重叠大小（字符数），显式传入优先，否则从 profile 读取
            source_type: 知识源类型（paper/project_doc/meeting_note/weekly_report/generic）

        Returns:
            List[dict]: chunk 列表
        """
        if not text.strip():
            return []

        profile = _get_chunk_profile(source_type)
        if chunk_size is None:
            chunk_size = profile["chunk_size"]
        if overlap is None:
            overlap = profile["overlap"]
        strategy = profile.get("strategy", "paragraph_first")

        logger.debug(
            f"Chunking source_type={source_type}, strategy={strategy}, "
            f"chunk_size={chunk_size}, overlap={overlap}"
        )

        # 根据策略选择切分方式
        if strategy == "heading_first":
            # 项目文档/周报/会议纪要：标题优先，段落合并
            return self._chunk_by_headings(text, chunk_size, overlap)
        elif source_type == "paper":
            # 论文类型：按章节标题切分
            return self._chunk_by_sections(text, chunk_size, overlap)
        else:
            # 通用类型/默认：按段落切分
            return self._chunk_by_paragraphs(text, chunk_size, overlap)

    def chunk_pages(
        self,
        pages: List[dict],
        chunk_size: Optional[int] = None,
        overlap: Optional[int] = None,
        source_type: str = "paper",
    ) -> List[dict]:
        """
        将 page-aware 的页面列表切分为 chunks。

        保留 page_start/page_end 和 block_types 信息。

        Args:
            pages: 页面列表，每个页面包含 page_num, blocks, text
            chunk_size: chunk 大小（字符数），显式传入优先
            overlap: 重叠大小（字符数），显式传入优先
            source_type: 知识源类型，默认 "paper"

        Returns:
            List[dict]: chunk 列表
        """
        if not pages:
            return []

        profile = _get_chunk_profile(source_type)
        if chunk_size is None:
            chunk_size = profile["chunk_size"]
        if overlap is None:
            overlap = profile["overlap"]

        chunks = []
        chunk_index = 0

        for page in pages:
            page_num = page.get("page_num", 0)
            blocks = page.get("blocks", [])

            if not blocks:
                # 如果没有 blocks，使用整个页面文本
                page_text = page.get("text", "")
                if page_text.strip() and len(page_text.strip()) >= 100:
                    chunks.append({
                        "chunk_index": chunk_index,
                        "text": page_text.strip(),
                        "section_title": None,
                        "section_path": None,
                        "page_start": page_num,
                        "page_end": page_num,
                        "block_types": ["paragraph"],
                        "is_reference": False,
                        "is_figure_caption": False,
                        "is_table": False,
                        "token_count": len(page_text) // 4,
                    })
                    chunk_index += 1
                continue

            # 按 blocks 生成 chunks
            current_text = ""
            current_section = None
            current_block_types = []
            current_page_start = page_num
            current_is_reference = False
            current_is_figure_caption = False
            current_is_table = False

            def _flush_current():
                """将 current_text 保存为一个 chunk。"""
                nonlocal chunk_index
                if not current_text.strip():
                    return
                # Reference/table 可能很短，放宽阈值到 30 字符
                min_len = 30 if (current_is_reference or current_is_table or current_is_figure_caption) else 100
                if len(current_text.strip()) < min_len:
                    return
                chunks.append({
                    "chunk_index": chunk_index,
                    "text": current_text.strip(),
                    "section_title": current_section,
                    "section_path": None,
                    "page_start": current_page_start,
                    "page_end": page_num,
                    "block_types": current_block_types,
                    "is_reference": current_is_reference,
                    "is_figure_caption": current_is_figure_caption,
                    "is_table": current_is_table,
                    "token_count": len(current_text) // 4,
                })
                chunk_index += 1

            def _reset_accumulator(new_text: str = "", new_section: str = None,
                                   new_block_types: list = None, new_page: int = None):
                """重置累积器状态。"""
                nonlocal current_text, current_section, current_block_types
                nonlocal current_page_start, current_is_reference
                nonlocal current_is_figure_caption, current_is_table
                current_text = new_text
                if new_section is not None:
                    current_section = new_section
                current_block_types = new_block_types if new_block_types is not None else []
                current_page_start = new_page if new_page is not None else page_num
                current_is_reference = False
                current_is_figure_caption = False
                current_is_table = False

            for block in blocks:
                block_type = block.get("block_type", "paragraph")
                block_text = block.get("text", "").strip()
                section_title = block.get("section_title")

                if not block_text:
                    continue

                # === Fix: heading 先 flush 旧文本，再更新 current_section ===
                if section_title:
                    _flush_current()
                    _reset_accumulator(new_section=section_title)

                # 检查是否是特殊类型
                is_reference = block_type == 'reference'
                is_figure_caption = block_type == 'image_description'
                is_table = block_type == 'table'

                # === Fix: 特殊类型 block 先 flush 旧文本 ===
                if is_reference or is_figure_caption or is_table:
                    _flush_current()
                    _reset_accumulator()

                # 更新特殊类型标志
                if is_reference:
                    current_is_reference = True
                if is_figure_caption:
                    current_is_figure_caption = True
                if is_table:
                    current_is_table = True

                # === Fix: 单 block 超过 chunk_size 时调用 _split_long_text ===
                if len(block_text) > chunk_size:
                    # 先保存已有的 current_text
                    _flush_current()
                    # 将长 block 拆分为子 chunks，保留 metadata
                    sub_chunks = self._split_long_text(
                        block_text, chunk_size, overlap, current_section
                    )
                    for sc in sub_chunks:
                        chunks.append({
                            "chunk_index": chunk_index,
                            "text": sc["text"],
                            "section_title": current_section,
                            "section_path": None,
                            "page_start": page_num,
                            "page_end": page_num,
                            "block_types": [block_type],
                            "is_reference": current_is_reference,
                            "is_figure_caption": current_is_figure_caption,
                            "is_table": current_is_table,
                            "token_count": sc.get("token_count", len(sc["text"]) // 4),
                        })
                        chunk_index += 1
                    _reset_accumulator()
                    continue

                # 检查累积后是否超过 chunk_size
                if len(current_text) + len(block_text) > chunk_size and current_text.strip():
                    _flush_current()
                    _reset_accumulator(
                        new_text=block_text + "\n\n",
                        new_block_types=[block_type],
                        new_page=page_num
                    )
                else:
                    current_text += block_text + "\n\n"
                    if block_type not in current_block_types:
                        current_block_types.append(block_type)

            # 处理最后的文本
            _flush_current()

        # 重新编号
        for i, chunk in enumerate(chunks):
            chunk["chunk_index"] = i

        return chunks

    def _chunk_by_sections(
        self, text: str, chunk_size: int, overlap: int
    ) -> List[dict]:
        """按章节标题切分文本。"""
        chunks = []
        sections = self._split_by_headers(text)

        chunk_index = 0
        for section in sections:
            section_title = section["title"]
            section_text = section["text"]

            if len(section_text) > chunk_size:
                # 章节过长，进一步切分
                sub_chunks = self._split_long_text(
                    section_text, chunk_size, overlap, section_title
                )
                for sub_chunk in sub_chunks:
                    sub_chunk["chunk_index"] = chunk_index
                    chunks.append(sub_chunk)
                    chunk_index += 1
            else:
                if len(section_text.strip()) >= 50:  # 过滤太短的 chunk
                    chunks.append({
                        "chunk_index": chunk_index,
                        "text": section_text.strip(),
                        "section_title": section_title,
                        "page_start": None,
                        "page_end": None,
                        "token_count": len(section_text) // 4,
                    })
                    chunk_index += 1

        return chunks

    def _chunk_by_headings(
        self, text: str, chunk_size: int, overlap: int
    ) -> List[dict]:
        """
        标题优先切分（中文项目文档/周报/会议纪要）。

        步骤：
        1. 先按标题切 section
        2. section 内段落合并（太短的和后续合并，太长则调用 _split_long_text）
        3. 确保 section_title 正确继承
        """
        sections = self._split_by_headers(text, detect_cn=True)
        if not sections:
            # 没检测到标题时，退化为段落切分
            return self._chunk_by_paragraphs(text, chunk_size, overlap)

        chunks = []
        chunk_index = 0

        for section in sections:
            section_title = section["title"]
            section_text = section["text"].strip()

            if not section_text:
                continue

            if len(section_text) <= chunk_size:
                if len(section_text) >= 50:
                    chunks.append({
                        "chunk_index": chunk_index,
                        "text": section_text,
                        "section_title": section_title or "",
                        "section_path": None,
                        "page_start": None,
                        "page_end": None,
                        "token_count": len(section_text) // 4,
                        "merged_headings": [],
                    })
                    chunk_index += 1
                else:
                    if chunks:
                        prev = chunks[-1]
                        prev["text"] += "\n\n" + section_text
                        prev["token_count"] = len(prev["text"]) // 4
                        if section_title:
                            prev.setdefault("merged_headings", []).append(section_title)
                    else:
                        chunks.append({
                            "chunk_index": chunk_index,
                            "text": section_text,
                            "section_title": section_title or "",
                            "section_path": None,
                            "page_start": None,
                            "page_end": None,
                            "token_count": len(section_text) // 4,
                            "merged_headings": [],
                        })
                        chunk_index += 1
            else:
                # 长 section：调用 _split_long_text
                sub_chunks = self._split_long_text(
                    section_text, chunk_size, overlap, section_title
                )
                for sc in sub_chunks:
                    sc["chunk_index"] = chunk_index
                    chunks.append(sc)
                    chunk_index += 1

        # 重新编号
        for i, chunk in enumerate(chunks):
            chunk["chunk_index"] = i

        return chunks

    def _chunk_by_paragraphs(
        self, text: str, chunk_size: int, overlap: int
    ) -> List[dict]:
        """按段落切分文本。"""
        # 先按双换行分段
        paragraphs = re.split(r'\n\s*\n', text)
        paragraphs = [p.strip() for p in paragraphs if p.strip()]

        chunks = []
        chunk_index = 0

        # 合并小段落
        current_text = ""
        current_section = ""

        for para in paragraphs:
            # 检测是否是章节标题
            section_title = self._detect_section_title(para)

            if section_title:
                # 保存之前的文本
                if current_text.strip() and len(current_text.strip()) >= 50:
                    chunks.extend(
                        self._create_chunks_from_text(
                            current_text.strip(), chunk_size, overlap,
                            current_section, chunk_index
                        )
                    )
                    chunk_index = len(chunks)

                current_section = section_title
                current_text = para + "\n\n"
            else:
                # 检查合并后是否超过 chunk_size
                if len(current_text) + len(para) > chunk_size and current_text.strip():
                    # 保存当前文本
                    if len(current_text.strip()) >= 50:
                        chunks.extend(
                            self._create_chunks_from_text(
                                current_text.strip(), chunk_size, overlap,
                                current_section, chunk_index
                            )
                        )
                        chunk_index = len(chunks)
                    current_text = para + "\n\n"
                else:
                    current_text += para + "\n\n"

        # 处理最后的文本
        if current_text.strip() and len(current_text.strip()) >= 50:
            chunks.extend(
                self._create_chunks_from_text(
                    current_text.strip(), chunk_size, overlap,
                    current_section, chunk_index
                )
            )

        # 重新编号
        for i, chunk in enumerate(chunks):
            chunk["chunk_index"] = i

        return chunks

    def _create_chunks_from_text(
        self, text: str, chunk_size: int, overlap: int,
        section_title: str, start_index: int
    ) -> List[dict]:
        """从文本创建 chunks。"""
        if len(text) <= chunk_size:
            return [{
                "chunk_index": start_index,
                "text": text,
                "section_title": section_title,
                "page_start": None,
                "page_end": None,
                "token_count": len(text) // 4,
            }]

        return self._split_long_text(text, chunk_size, overlap, section_title)

    def _split_long_text(
        self, text: str, chunk_size: int, overlap: int,
        section_title: str, min_chunk_chars: int = 60,
    ) -> List[dict]:
        """将长文本按句子边界切分，支持中英文标点。"""
        chunks = []
        start = 0
        text_len = len(text)

        while start < text_len:
            end = min(start + chunk_size, text_len)

            if end < text_len:
                # 句子边界切分优先级：中文标点 > 英文标点 > 换行 > 空格 > 强制
                boundary = -1

                # 1. 中文句末标点：。！？；
                for sep in ['。', '！', '？', '；']:
                    pos = text.rfind(sep, start, end)
                    if pos > boundary:
                        boundary = pos + 1

                # 2. 英文句末标点
                if boundary <= start:
                    for sep in ['. ', '.\n', '! ', '? ']:
                        pos = text.rfind(sep, start, end)
                        if pos > boundary:
                            boundary = pos + len(sep)

                # 3. 换行符
                if boundary <= start:
                    boundary = text.rfind('\n', start, end)
                    if boundary > start:
                        boundary += 1

                # 4. 空格
                if boundary <= start:
                    boundary = text.rfind(' ', start, end)
                    if boundary > start:
                        boundary += 1

                # 5. 强制切分
                if boundary <= start:
                    boundary = end

                end = boundary

            chunk_text = text[start:end].strip()

            if chunk_text and len(chunk_text) >= min_chunk_chars:
                chunks.append({
                    "chunk_index": len(chunks),
                    "text": chunk_text,
                    "section_title": section_title,
                    "page_start": None,
                    "page_end": None,
                    "token_count": len(chunk_text) // 4,
                })

            # 移动到下一个位置
            next_start = end - overlap
            if next_start <= start:
                next_start = start + max(chunk_size // 2, min_chunk_chars)
            start = next_start

            if start >= text_len:
                break

        return chunks

    def _split_by_headers(self, text: str, detect_cn: bool = False) -> List[dict]:
        """按标题切分文本，支持 Markdown 格式、论文标题和中文工作文档标题。"""
        sections = []
        current_section = {"title": "", "text": ""}

        for line in text.split('\n'):
            line_stripped = line.strip()

            is_header = False
            header_title = ""

            # 1. Markdown 标题（# ## ###）
            md_match = re.match(r'^(#{1,3})\s+(.+)$', line)
            if md_match:
                is_header = True
                header_title = md_match.group(2).strip()

            # 2. 中文工作文档标题（保守：短行 + 匹配预定义列表）
            elif detect_cn and self._detect_chinese_heading(line_stripped):
                is_header = True
                header_title = line_stripped

            # 3. 全大写标题（如 ABSTRACT, INTRODUCTION）
            elif re.match(r'^[A-Z][A-Z\s]{5,}$', line_stripped):
                is_header = True
                header_title = line_stripped

            # 4. 数字编号标题（如 "1. Introduction", "2.1 Data"）
            elif re.match(r'^\d+\.?\d*\.?\s+[A-Z]', line_stripped):
                is_header = True
                header_title = line_stripped

            # 5. 论文章节关键词
            elif any(keyword in line_stripped.lower() for keyword in PAPER_SECTION_KEYWORDS):
                if len(line_stripped) < 50:
                    is_header = True
                    header_title = line_stripped

            if is_header:
                if current_section["text"].strip():
                    sections.append(current_section)
                current_section = {
                    "title": header_title,
                    "text": line + '\n',
                }
            else:
                current_section["text"] += line + '\n'

        if current_section["text"].strip():
            sections.append(current_section)

        return sections

    def _detect_chinese_heading(self, line: str) -> bool:
        """判断一行是否为中文工作文档标题（保守）。"""
        if not line:
            return False
        # 太长的行不是标题
        if len(line) > 40:
            return False
        # 纯数字或纯符号不是标题
        if re.match(r'^[\d\s\.\,\;\:\!\?\-]+$', line):
            return False

        line_clean = line.strip().lstrip('#').strip()

        # 1. 预定义的中文工作标题匹配
        for heading in CN_WORK_HEADINGS:
            if line_clean == heading:
                return True
            # 对于长度 ≥ 4 的标题，允许 startswith（如"本周计划"匹配"本周计划与安排"）
            if len(heading) >= 4 and line_clean.startswith(heading) and len(line_clean) <= len(heading) + 10:
                return True

        # 2. 中文编号 + 短文本
        if CN_NUMBER_PREFIX.match(line_clean) and len(line_clean) <= 30:
            return True

        # 3. Markdown #/## + 中文内容（已经在 _split_by_headers 处理，这里做额外检测）
        if re.match(r'^#{1,3}\s', line) and re.search(r'[一-鿿]', line):
            return True

        return False

    def _detect_section_title(self, text: str) -> str:
        """检测文本是否是章节标题。"""
        first_line = text.split('\n')[0].strip()

        # 优先用中文标题检测
        if self._detect_chinese_heading(first_line):
            return first_line

        for pattern in SECTION_PATTERNS:
            if re.match(pattern, first_line, re.IGNORECASE):
                return first_line

        return ""


    def chunk_quality_report(self, chunks: List[dict]) -> dict:
        """
        评估 chunk 切分质量。

        Args:
            chunks: chunk 列表

        Returns:
            dict: {
                "chunk_count": int,
                "avg_chunk_chars": float,
                "max_chunk_chars": int,
                "min_chunk_chars": int,
                "chunks_over_size_count": int,
                "reference_chunk_count": int,
                "table_chunk_count": int,
                "figure_caption_chunk_count": int,
                "section_title_coverage": float,
                "chunks_with_page": int,
                "chunks_with_page_ratio": float,
            }
        """
        if not chunks:
            return {"chunk_count": 0, "error": "empty chunks"}

        char_lengths = [len(c.get("text", "")) for c in chunks]
        chunk_size_limit = settings.MAX_CHARS_PER_CHUNK

        report = {
            "chunk_count": len(chunks),
            "avg_chunk_chars": round(sum(char_lengths) / len(char_lengths), 1),
            "max_chunk_chars": max(char_lengths),
            "min_chunk_chars": min(char_lengths),
            "chunks_over_size_count": sum(1 for l in char_lengths if l > chunk_size_limit),
            "reference_chunk_count": sum(1 for c in chunks if c.get("is_reference")),
            "table_chunk_count": sum(1 for c in chunks if c.get("is_table")),
            "figure_caption_chunk_count": sum(1 for c in chunks if c.get("is_figure_caption")),
            "section_title_coverage": round(
                sum(1 for c in chunks if c.get("section_title")) / len(chunks), 3
            ),
            "chunks_with_page": sum(1 for c in chunks if c.get("page_start") is not None),
            "chunks_with_page_ratio": round(
                sum(1 for c in chunks if c.get("page_start") is not None) / len(chunks), 3
            ),
        }

        return report


# 全局实例
knowledge_chunking_service = KnowledgeChunkingService()
