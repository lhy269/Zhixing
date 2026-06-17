"""
Report Quality Critic Service

增强型质量检查：虚构事实、citation 支撑、风格合规、过度夸大。
"""

import json
import logging
from typing import Dict, Any, List, Optional

from ..prompts.report_quality_critic_prompt import REPORT_QUALITY_CRITIC_PROMPT

logger = logging.getLogger(__name__)


def _get_llm_client():
    from ..core.llm import llm_client
    return llm_client


class ReportQualityCriticService:
    """增强型汇报质量审核。"""

    def review(
        self,
        content: str,
        work_notes: str = "",
        evidence_pack: Optional[Dict[str, Any]] = None,
        writing_style: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        审核汇报质量。

        Args:
            content: 汇报全文
            work_notes: 用户原始工作描述
            evidence_pack: 材料证据
            writing_style: 写作风格 profile

        Returns:
            {
                "pass": bool,
                "issues": list[str],
                "checks": dict,
            }
        """
        # 快速本地检查
        local_issues = self._local_checks(content, work_notes, evidence_pack)

        # 构建 LLM critic 输入
        evidence_summary = self._summarize_evidence(evidence_pack) if evidence_pack else "无材料证据"
        style_summary = json.dumps(writing_style, ensure_ascii=False) if writing_style else "无特定风格要求"

        prompt = REPORT_QUALITY_CRITIC_PROMPT.format(
            content=content[:8000],
            work_notes=work_notes[:2000] if work_notes else "无工作描述",
            evidence_summary=evidence_summary[:2000],
            style_summary=style_summary[:500],
        )

        try:
            response = _get_llm_client().chat(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=800,
                temperature=0.1,
            )
            critic_result = self._parse_critic(response)
        except Exception as e:
            logger.warning(f"LLM critic failed: {e}")
            critic_result = {"pass": len(local_issues) == 0, "issues": local_issues, "checks": {}}

        # 合并本地和 LLM 检查
        all_issues = local_issues + critic_result.get("issues", [])
        all_pass = len(all_issues) == 0 and critic_result.get("pass", True)

        return {
            "pass": all_pass,
            "issues": all_issues,
            "local_issues": local_issues,
            "checks": critic_result.get("checks", {}),
        }

    def _local_checks(
        self, content: str, work_notes: str, evidence_pack: Optional[Dict]
    ) -> List[str]:
        """快速本地检查（不调 LLM）。"""
        issues = []

        # 内容过短
        if len(content) < 100:
            issues.append("报告内容过短（< 100 字符）")

        # 有材料但无 citation
        if evidence_pack:
            items = evidence_pack.get("items", [])
            if items and "[E" not in content:
                issues.append("有材料证据但报告中没有 citation [Ex]")

        # 过度夸大措辞
        exaggeration_keywords = ["重大突破", "全球领先", "前所未有", "颠覆性", "世界一流"]
        for kw in exaggeration_keywords:
            if kw in content:
                issues.append(f"存在过度夸大措辞: '{kw}'")

        # 用户无工作描述但报告中有大量具体成果
        if not work_notes or len(work_notes.strip()) < 30:
            # 粗略检查是否有看起来像具体成果的表述
            if "完成" in content and len(content) > 500:
                issues.append("用户工作描述不足，报告可能包含未经验证的工作成果")

        return issues

    def _summarize_evidence(self, evidence_pack: Dict) -> str:
        items = evidence_pack.get("items", [])
        if not items:
            return "无"
        parts = []
        for item in items[:5]:
            eid = item.get("evidence_id", "")
            title = item.get("source_title", "")
            text = (item.get("text", "") or "")[:100]
            parts.append(f"[{eid}] {title}: {text}")
        return "\n".join(parts)

    @staticmethod
    def _parse_critic(response: str) -> Dict[str, Any]:
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                return json.loads(response[json_start:json_end])
        except json.JSONDecodeError:
            pass
        return {"pass": True, "issues": [], "checks": {}}
