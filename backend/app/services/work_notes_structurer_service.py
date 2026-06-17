"""
Work Notes Structurer Service

将用户粗略工作描述结构化为 JSON。
"""

import json
import logging
from typing import Dict, Any, Optional

from ..prompts.work_notes_structurer_prompt import WORK_NOTES_STRUCTURER_PROMPT

logger = logging.getLogger(__name__)


def _get_llm_client():
    from ..core.llm import llm_client
    return llm_client


def _parse_structured_response(response: str) -> Dict[str, Any]:
    """解析 LLM 返回的结构化 JSON。"""
    try:
        # 提取 JSON 块
        json_start = response.find("{")
        json_end = response.rfind("}") + 1
        if json_start >= 0 and json_end > json_start:
            return json.loads(response[json_start:json_end])
    except json.JSONDecodeError:
        pass

    # 降级：返回原始文本作为 implementation
    return {
        "reading": [],
        "implementation": [response[:500]],
        "evaluation": [],
        "findings": [],
        "next_plan": [],
        "risks": [],
        "missing_information": [],
    }


class WorkNotesStructurerService:
    """将用户粗略工作描述结构化为 JSON。"""

    def structure(
        self,
        work_notes: str,
    ) -> Dict[str, Any]:
        """
        解析用户工作描述。

        Args:
            work_notes: 用户粗略输入

        Returns:
            {
                "reading": list[str],
                "implementation": list[str],
                "evaluation": list[str],
                "findings": list[str],
                "next_plan": list[str],
                "risks": list[str],
                "missing_information": list[str],
            }
        """
        if not work_notes or not work_notes.strip():
            return {
                "reading": [], "implementation": [], "evaluation": [],
                "findings": [], "next_plan": [], "risks": [],
                "missing_information": ["用户未提供工作描述"],
            }

        prompt = WORK_NOTES_STRUCTURER_PROMPT.format(work_notes=work_notes.strip())

        try:
            response = _get_llm_client().chat(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=1000,
                temperature=0.2,
            )
            structured = _parse_structured_response(response)
            logger.info(f"Work notes structured: {len(work_notes)} chars → {sum(len(v) for v in structured.values())} items")
            return structured
        except Exception as e:
            logger.error(f"Work notes structuring failed: {e}")
            return {
                "reading": [], "implementation": [work_notes],
                "evaluation": [], "findings": [], "next_plan": [],
                "risks": [], "missing_information": [],
            }
