"""
Citation Extractor

提取引用数量。
"""

from typing import Dict, Any
from ...base import BaseTool, ToolResult


class CitationExtractorTool(BaseTool):
    """引用数量提取工具"""

    name = "citation_extractor"
    description = "提取引用数量"
    parameters = {
        "type": "object",
        "properties": {
            "external_metadata": {
                "type": "object",
                "description": "外部元数据"
            }
        },
        "required": ["external_metadata"]
    }

    def execute(self, external_metadata: Dict[str, Any]) -> ToolResult:
        """
        执行引用数量提取

        Args:
            external_metadata: 外部元数据

        Returns:
            ToolResult: 提取结果
        """
        try:
            # 从外部元数据中提取引用数量
            citation_count = external_metadata.get("citation_count", {})
            provider = external_metadata.get("provider", "")

            if citation_count:
                value = citation_count.get("value")
                if value is not None and value > 0:
                    return ToolResult(
                        success=True,
                        data={
                            "value": value,
                            "citation_provider": provider,
                            "evidence": citation_count.get("evidence", ""),
                            "confidence": citation_count.get("confidence", 0.8),
                        },
                        tool_name=self.name,
                    )

            # 没有有效的引用数量
            return ToolResult(
                success=True,
                data={
                    "value": None,
                    "citation_provider": None,
                    "evidence": "",
                    "confidence": 0.0,
                },
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )


# 创建全局实例
citation_extractor_tool = CitationExtractorTool()
