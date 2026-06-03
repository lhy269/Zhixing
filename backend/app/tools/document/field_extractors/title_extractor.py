"""
Title Extractor

从首页区块中提取标题。
"""

import re
from typing import Dict, Any
from ...base import BaseTool, ToolResult


class TitleExtractorTool(BaseTool):
    """标题提取工具"""

    name = "title_extractor"
    description = "从首页区块中提取标题"
    parameters = {
        "type": "object",
        "properties": {
            "sections": {
                "type": "object",
                "description": "首页区块"
            },
            "pdf_metadata": {
                "type": "object",
                "description": "PDF元数据"
            }
        },
        "required": ["sections"]
    }

    def execute(self, sections: Dict[str, Any], pdf_metadata: Dict = None) -> ToolResult:
        """
        执行标题提取

        Args:
            sections: 首页区块
            pdf_metadata: PDF元数据

        Returns:
            ToolResult: 提取结果
        """
        try:
            candidates = []

            # 1. 从 title_block 提取
            title_block = sections.get("title_block", {})
            title_text = title_block.get("text", "")
            if title_text and self._is_valid_title(title_text):
                candidates.append({
                    "value": title_text,
                    "evidence": "title_block",
                    "confidence": 0.9,
                })

            # 2. 从 PDF metadata 提取
            if pdf_metadata:
                metadata_title = pdf_metadata.get("title", "")
                if metadata_title and self._is_valid_title(metadata_title):
                    candidates.append({
                        "value": metadata_title,
                        "evidence": "pdf_metadata",
                        "confidence": 0.85,
                    })

            # 3. 从 journal_header 提取（作为备选）
            journal_header = sections.get("journal_header", {})
            journal_text = journal_header.get("text", "")
            if journal_text and self._is_valid_title(journal_text):
                candidates.append({
                    "value": journal_text,
                    "evidence": "journal_header",
                    "confidence": 0.5,
                })

            # 选择置信度最高的候选
            if candidates:
                best = max(candidates, key=lambda x: x["confidence"])
                return ToolResult(
                    success=True,
                    data=best,
                    tool_name=self.name,
                )

            return ToolResult(
                success=True,
                data={"value": None, "evidence": "", "confidence": 0.0},
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _is_valid_title(self, title: str) -> bool:
        """
        验证标题是否有效

        Args:
            title: 标题

        Returns:
            bool: 是否有效
        """
        if not title or len(title) < 5:
            return False

        # 过滤噪声
        noise_keywords = [
            'contents lists available', 'sciencedirect', 'journal homepage',
            'article info', 'abstract', 'keywords', 'research article',
            'review article', 'regular articles'
        ]

        title_lower = title.lower()
        if any(keyword in title_lower for keyword in noise_keywords):
            return False

        # 检查是否像页眉
        if title.isupper() and len(title) < 30:
            return False

        return True


# 创建全局实例
title_extractor_tool = TitleExtractorTool()
