"""
PDF Markdown Cleaner

清洗 PDF 转换后的 Markdown，分离正文/图表说明/表格/References。
"""

import re
import logging
from typing import Dict, Any, List

from .pdf_block_classifier import PDFBlockClassifier

logger = logging.getLogger(__name__)


class PDFMarkdownCleaner:
    """PDF Markdown 清洗器"""

    def __init__(self):
        self.classifier = PDFBlockClassifier()

    def clean(self, pages: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        清洗 PDF 页面，分离正文/图表说明/表格/References。

        Args:
            pages: 页面列表，每个页面包含 page_num, markdown, text

        Returns:
            {
                "body_markdown": str,      # 正文 markdown
                "figure_markdown": str,    # 图表说明 markdown
                "table_markdown": str,     # 表格 markdown
                "reference_markdown": str, # 参考文献 markdown
                "pages": list[dict],       # 带 blocks 的页面
                "stats": dict,             # 统计信息
            }
        """
        # 重置分类器
        self.classifier.reset()

        body_blocks = []
        figure_blocks = []
        table_blocks = []
        reference_blocks = []
        all_pages = []

        for page in pages:
            page_num = page.get("page_num", 0)
            page_text = page.get("text", "")

            # 对页面进行分类
            blocks = self.classifier.classify_page_blocks(page_text, page_num)

            # 分离不同类型的块
            for block in blocks:
                block_type = block.get("block_type", "paragraph")

                if block_type == 'reference':
                    reference_blocks.append(block)
                elif block_type == 'image_description':
                    figure_blocks.append(block)
                elif block_type == 'table':
                    table_blocks.append(block)
                elif block_type == 'noise':
                    # 噪声块忽略
                    continue
                else:
                    # heading 和 paragraph 都是正文
                    body_blocks.append(block)

            # 保存带 blocks 的页面
            all_pages.append({
                **page,
                "blocks": blocks,
            })

        # 生成各部分 markdown
        body_markdown = self._blocks_to_markdown(body_blocks)
        figure_markdown = self._blocks_to_markdown(figure_blocks)
        table_markdown = self._blocks_to_markdown(table_blocks)
        reference_markdown = self._blocks_to_markdown(reference_blocks)

        # 统计信息
        stats = {
            "total_pages": len(pages),
            "body_block_count": len(body_blocks),
            "heading_count": sum(1 for b in body_blocks if b.get("block_type") == "heading"),
            "table_block_count": len(table_blocks),
            "image_description_block_count": len(figure_blocks),
            "reference_block_count": len(reference_blocks),
        }

        return {
            "body_markdown": body_markdown,
            "figure_markdown": figure_markdown,
            "table_markdown": table_markdown,
            "reference_markdown": reference_markdown,
            "pages": all_pages,
            "stats": stats,
        }

    def _blocks_to_markdown(self, blocks: List[Dict[str, Any]]) -> str:
        """将块列表转换为 markdown"""
        parts = []
        for block in blocks:
            text = block.get("text", "").strip()
            if text:
                parts.append(text)
        return "\n\n".join(parts)


# 全局实例
pdf_markdown_cleaner = PDFMarkdownCleaner()
