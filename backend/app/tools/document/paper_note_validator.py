"""
Paper Note Validator

校验 LLM 输出的 PaperNote 是否符合规范。
"""

from typing import Dict, Any, List
from ..base import BaseTool, ToolResult


class PaperNoteValidatorTool(BaseTool):
    """论文笔记校验工具"""

    name = "paper_note_validator"
    description = "校验 LLM 输出的 PaperNote 是否符合规范"
    parameters = {
        "type": "object",
        "properties": {
            "note_data": {
                "type": "object",
                "description": "待校验的笔记数据"
            },
            "paper_id": {
                "type": "string",
                "description": "论文 ID"
            },
            "valid_chunk_ids": {
                "type": "array",
                "description": "有效的 chunk ID 列表",
                "items": {"type": "string"}
            }
        },
        "required": ["note_data", "paper_id"]
    }

    # 必须包含的字段
    REQUIRED_FIELDS = [
        "problem", "method", "contribution",
        "experiment", "results", "limitations", "relevance"
    ]

    # 每个字段必须包含的子字段
    FIELD_REQUIRED = ["summary", "evidence_chunk_ids", "confidence"]

    def execute(
        self,
        note_data: Dict[str, Any],
        paper_id: str,
        valid_chunk_ids: List[str] = None,
    ) -> ToolResult:
        """
        执行校验

        Args:
            note_data: 待校验的笔记数据
            paper_id: 论文 ID
            valid_chunk_ids: 有效的 chunk ID 列表

        Returns:
            ToolResult: 校验结果
        """
        errors = []
        warnings = []

        # 检查必须字段是否存在
        for field in self.REQUIRED_FIELDS:
            if field not in note_data:
                errors.append(f"Missing required field: {field}")
                continue

            field_data = note_data[field]

            # 检查字段是否包含 summary
            if "summary" not in field_data:
                errors.append(f"Field '{field}' missing 'summary'")
            elif not field_data["summary"]:
                errors.append(f"Field '{field}' has empty summary")

            # 检查字段是否包含 evidence_chunk_ids
            if "evidence_chunk_ids" not in field_data:
                errors.append(f"Field '{field}' missing 'evidence_chunk_ids'")

            # 检查 confidence
            if "confidence" not in field_data:
                errors.append(f"Field '{field}' missing 'confidence'")
            else:
                confidence = field_data["confidence"]
                if not (0 <= confidence <= 1):
                    errors.append(f"Field '{field}' confidence must be between 0 and 1")

                # 如果 evidence_chunk_ids 为空，confidence 不应高于 0.4
                chunk_ids = field_data.get("evidence_chunk_ids", [])
                if not chunk_ids and confidence > 0.4:
                    warnings.append(f"Field '{field}' has no evidence but confidence={confidence}")

                # 校验 evidence_chunk_ids 是否属于当前 paper
                if valid_chunk_ids and chunk_ids:
                    invalid_ids = [cid for cid in chunk_ids if cid not in valid_chunk_ids]
                    if invalid_ids:
                        errors.append(f"Field '{field}' has invalid chunk IDs: {invalid_ids}")

        # 检查 read_priority
        if "read_priority" in note_data:
            priority = note_data["read_priority"]
            if priority not in ["high", "medium", "low"]:
                errors.append(f"Invalid read_priority: {priority}")

        # 检查 overall_summary
        if "overall_summary" in note_data:
            if not note_data["overall_summary"]:
                warnings.append("overall_summary is empty")

        is_valid = len(errors) == 0

        return ToolResult(
            success=True,
            data={
                "is_valid": is_valid,
                "errors": errors,
                "warnings": warnings,
            },
            tool_name=self.name,
        )


# 创建全局实例
paper_note_validator_tool = PaperNoteValidatorTool()
