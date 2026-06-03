"""
Abstract Extractor

从首页区块中提取摘要。
"""

import re
from typing import Dict, Any
from ...base import BaseTool, ToolResult


class AbstractExtractorTool(BaseTool):
    """摘要提取工具"""

    name = "abstract_extractor"
    description = "从首页区块中提取摘要"
    parameters = {
        "type": "object",
        "properties": {
            "sections": {
                "type": "object",
                "description": "首页区块"
            }
        },
        "required": ["sections"]
    }

    def execute(self, sections: Dict[str, Any]) -> ToolResult:
        """
        执行摘要提取

        Args:
            sections: 首页区块

        Returns:
            ToolResult: 提取结果
        """
        try:
            abstract_block = sections.get("abstract_block", {})
            abstract_text = abstract_block.get("text", "")

            if not abstract_text:
                return ToolResult(
                    success=True,
                    data={"value": None, "evidence": "", "confidence": 0.0},
                    tool_name=self.name,
                )

            # 清理摘要文本
            cleaned_abstract = self._clean_abstract(abstract_text)

            if cleaned_abstract and len(cleaned_abstract) > 20:
                return ToolResult(
                    success=True,
                    data={
                        "value": cleaned_abstract,
                        "evidence": abstract_text,
                        "confidence": 0.9,
                    },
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

    def _clean_abstract(self, text: str) -> str:
        """
        清理摘要文本

        Args:
            text: 摘要文本

        Returns:
            str: 清理后的文本
        """
        # 移除摘要标题
        text = re.sub(r'^Abstract\s*[-:]*\s*', '', text, flags=re.IGNORECASE)
        text = re.sub(r'^ABSTRACT\s*[-:]*\s*', '', text)
        text = re.sub(r'^A\s+B\s+S\s+T\s+R\s+A\s+C\s+T\s*[-:]*\s*', '', text)

        # 移除首尾空白
        text = text.strip()

        # 限制长度
        if len(text) > 1500:
            text = text[:1500] + '...'

        return text


# 创建全局实例
abstract_extractor_tool = AbstractExtractorTool()
