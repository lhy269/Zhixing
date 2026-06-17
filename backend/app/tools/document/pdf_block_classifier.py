"""
PDF Block Classifier

给每行或段落分类：
- heading
- paragraph
- table
- figure_caption
- image_description
- reference
- noise

规则优先，不使用 LLM。
"""

import re
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)

# Heading 规则
HEADING_PATTERNS = [
    # 全大写标题（如 ABSTRACT, INTRODUCTION）
    r"^(Abstract|ABSTRACT|Introduction|INTRODUCTION|Conclusion|CONCLUSION|References|REFERENCES|Acknowledgment|ACKNOWLEDGMENT)$",
    # 罗马数字编号标题（如 I. INTRODUCTION）
    r"^[IVX]+\.\s+[A-Z][A-Z\s\-]+$",
    # 数字编号标题（如 1. Introduction）
    r"^\d+\.\s+[A-Z][a-z]+",
    # Markdown 标题
    r"^#{1,3}\s+.+$",
]

# Image Description 规则
IMAGE_DESCRIPTION_PATTERNS = [
    # 图片占位符
    r"^!\[.*\]$",
    # 中文图像描述标题
    r"^###\s+\d+\)\s+图表类型",
    r"^###\s+\d+\)\s+主要数据/趋势",
    r"^###\s+\d+\)\s+关键发现",
    # 图像描述开头
    r"^这张图片展示",
    r"^该图属于",
    r"^Fig\.\s+\d+.*图",
]

# Table 规则
TABLE_PATTERNS = [
    # 表格标题（全大写）
    r"^[A-Z][A-Z\s]+(PERFORMANCE|DESCRIPTION|SCALE|COST|DATASET|MODEL)$",
    # 表格内容（多列数据）
    r"^\w+\s+\d+\.\d+\s+\d+\.\d+\s+\d+\.\d+",
    # 表格分隔符
    r"^[-=]+$",
]

# Reference 规则
REFERENCE_PATTERNS = [
    # 参考文献格式
    r"^\[\d+\]\s+",
    r"^\d+\.\s+[A-Z].*\d{4}",
]

# Noise 规则
NOISE_PATTERNS = [
    # 页码
    r"^\d+$",
    # 页眉页脚
    r"^(Authorized licensed use|Downloaded from|IEEE)",
    # 空行或只有标点
    r"^[.,;:!?]+$",
]


class PDFBlockClassifier:
    """PDF 文本块分类器"""

    def __init__(self):
        self.in_reference_section = False
        self.current_section = ""

    def classify_page_blocks(self, page_text: str, page_num: int) -> List[Dict[str, Any]]:
        """
        对一页文本进行分类。

        Args:
            page_text: 页面文本
            page_num: 页码

        Returns:
            块列表，每个块包含：
                - block_id: str
                - block_type: str
                - text: str
                - page_num: int
                - section_title: str | None
                - metadata: dict
        """
        blocks = []
        lines = page_text.split('\n')
        current_block_lines = []
        current_block_type = 'paragraph'

        for line in lines:
            line_stripped = line.strip()
            if not line_stripped:
                # 空行，结束当前块
                if current_block_lines:
                    blocks.append(self._create_block(
                        current_block_lines, current_block_type, page_num
                    ))
                    current_block_lines = []
                continue

            # 检测行类型
            line_type = self._classify_line(line_stripped)

            # 如果类型变化，结束当前块
            if line_type != current_block_type and current_block_lines:
                blocks.append(self._create_block(
                    current_block_lines, current_block_type, page_num
                ))
                current_block_lines = []

            current_block_type = line_type
            current_block_lines.append(line_stripped)

        # 处理最后一块
        if current_block_lines:
            blocks.append(self._create_block(
                current_block_lines, current_block_type, page_num
            ))

        return blocks

    def _classify_line(self, line: str) -> str:
        """对单行文本进行分类"""
        # 检查是否在 References 部分
        if self.in_reference_section:
            if self._is_heading(line):
                # 新的 heading 可能结束 References 部分
                self.in_reference_section = False
            else:
                return 'reference'

        # 检查 heading
        if self._is_heading(line):
            self.current_section = line
            if line.upper() in ('REFERENCES', 'REFERENCE'):
                self.in_reference_section = True
            return 'heading'

        # 检查 image_description
        if self._is_image_description(line):
            return 'image_description'

        # 检查 table
        if self._is_table(line):
            return 'table'

        # 检查 noise
        if self._is_noise(line):
            return 'noise'

        # 默认为 paragraph
        return 'paragraph'

    def _is_heading(self, line: str) -> bool:
        """检查是否是标题"""
        for pattern in HEADING_PATTERNS:
            if re.match(pattern, line, re.IGNORECASE):
                return True
        return False

    def _is_image_description(self, line: str) -> bool:
        """检查是否是图像描述"""
        for pattern in IMAGE_DESCRIPTION_PATTERNS:
            if re.match(pattern, line, re.IGNORECASE):
                return True
        return False

    def _is_table(self, line: str) -> bool:
        """检查是否是表格"""
        for pattern in TABLE_PATTERNS:
            if re.match(pattern, line, re.IGNORECASE):
                return True
        return False

    def _is_noise(self, line: str) -> bool:
        """检查是否是噪声"""
        for pattern in NOISE_PATTERNS:
            if re.match(pattern, line, re.IGNORECASE):
                return True
        return False

    def _create_block(
        self, lines: List[str], block_type: str, page_num: int
    ) -> Dict[str, Any]:
        """创建一个块"""
        text = '\n'.join(lines)
        block_id = f"p{page_num}-b{hash(text) % 10000}"

        section_title = None
        if block_type == 'heading':
            section_title = text.strip()

        return {
            "block_id": block_id,
            "block_type": block_type,
            "text": text,
            "page_num": page_num,
            "section_title": section_title,
            "metadata": {
                "line_count": len(lines),
                "char_count": len(text),
            },
        }

    def reset(self):
        """重置分类器状态"""
        self.in_reference_section = False
        self.current_section = ""


# 全局实例
pdf_block_classifier = PDFBlockClassifier()
