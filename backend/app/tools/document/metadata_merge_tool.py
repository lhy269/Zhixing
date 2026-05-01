"""
Metadata Merge Tool

合并多个来源的元数据。
"""

from typing import Dict, List, Any
from ..base import BaseTool, ToolResult


class MetadataMergeTool(BaseTool):
    """元数据合并工具"""

    name = "metadata_merge_tool"
    description = "合并多个来源的元数据，选择置信度最高的结果"
    parameters = {
        "type": "object",
        "properties": {
            "metadata_sources": {
                "type": "array",
                "description": "元数据来源列表",
                "items": {
                    "type": "object"
                }
            }
        },
        "required": ["metadata_sources"]
    }

    def execute(self, metadata_sources: List[Dict[str, Any]]) -> ToolResult:
        """
        执行元数据合并

        Args:
            metadata_sources: 元数据来源列表

        Returns:
            ToolResult: 合并结果
        """
        try:
            merged = {}

            # 定义字段优先级
            field_priority = [
                "title",
                "authors",
                "doi",
                "published_date",
                "source",
                "abstract",
                "citation_count",
            ]

            # 合并每个字段
            for field in field_priority:
                merged[field] = self._merge_field(field, metadata_sources)

            return ToolResult(
                success=True,
                data=merged,
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _merge_field(self, field: str, sources: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        合并单个字段

        Args:
            field: 字段名
            sources: 元数据来源列表

        Returns:
            Dict: 合并后的字段值
        """
        candidates = []

        # 收集所有候选值
        for source in sources:
            if field in source:
                candidate = source[field]
                if isinstance(candidate, dict):
                    # 新格式：包含value、evidence、confidence
                    if candidate.get("value"):
                        candidates.append(candidate)
                else:
                    # 旧格式：直接值
                    if candidate:
                        candidates.append({
                            "value": candidate,
                            "evidence": "unknown",
                            "confidence": 0.5,
                        })

        if not candidates:
            return {
                "value": None,
                "evidence": "",
                "confidence": 0.0,
            }

        # 选择置信度最高的候选值
        best_candidate = max(candidates, key=lambda x: x.get("confidence", 0))

        return best_candidate


# 创建全局实例
metadata_merge_tool = MetadataMergeTool()
