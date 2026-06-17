"""
Intent Planner — 规则优先，不依赖 LLM。

从用户输入判断 intent：knowledge_qa / report_generation / style_update /
project_alignment / chat。
"""

import re
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

RULE_INTENTS = [
    {
        "intent": "report_generation",
        "keywords": ["生成汇报", "生成报告", "写周报", "写一份", "整理成文档",
                     "汇报文档", "report", "生成一份", "帮我写", "出周报", "出报告"],
        "needs_retrieval": True,
        "needs_report": True,
        "needs_style": True,
    },
    {
        "intent": "style_update",
        "keywords": ["风格", "语气", "写作习惯", "像我之前", "正式", "简洁",
                     "科研汇报", "按照", "以后用", "汇报风格", "修改风格"],
        "needs_retrieval": False,
        "needs_report": False,
        "needs_style": True,
    },
    {
        "intent": "project_alignment",
        "keywords": ["项目对齐", "当前进展", "风险", "下一步计划", "可借鉴",
                     "alignment", "分析项目", "建议", "扩展方向"],
        "needs_retrieval": True,
        "needs_report": False,
        "needs_style": False,
    },
    {
        "intent": "knowledge_qa",
        "keywords": ["什么", "为什么", "如何", "解释", "总结", "问一下",
                     "内容", "讲什么", "是", "哪个", "多少", "对比",
                     "方法", "结果", "实验", "贡献", "局限", "?", "？"],
        "needs_retrieval": True,
        "needs_report": False,
        "needs_style": False,
    },
]


class IntentPlanner:
    """规则优先的意图规划器。"""

    def plan(
        self,
        message: str,
        mode: str = "auto",
        has_sources: bool = True,
    ) -> Dict[str, Any]:
        """
        判断用户意图。

        Args:
            message: 用户输入
            mode: 前端模式 auto/qa/report/style
            has_sources: 是否有可用知识源

        Returns:
            {
                "intent": str,
                "confidence": float,
                "reason": str,
                "needs_retrieval": bool,
                "needs_report": bool,
                "needs_style": bool,
            }
        """
        message_lower = message.strip().lower()

        # Mode override
        mode_map = {
            "qa": "knowledge_qa",
            "report": "report_generation",
            "style": "style_update",
        }
        if mode in mode_map:
            intent_name = mode_map[mode]
            rule = next((r for r in RULE_INTENTS if r["intent"] == intent_name), None)
            if rule:
                return self._result(rule, f"mode override: {mode}", 1.0)

        # Keyword matching
        best = None
        best_count = 0
        for rule in RULE_INTENTS:
            hits = sum(1 for kw in rule["keywords"] if kw in message_lower)
            if hits > best_count:
                best = rule
                best_count = hits

        if best and best_count > 0:
            return self._result(best, f"matched {best_count} keywords", min(0.7 + best_count * 0.05, 0.95))

        # 无匹配 → knowledge_qa 或 chat
        if has_sources:
            rule = RULE_INTENTS[-1]  # knowledge_qa as default
            return self._result(rule, "default to knowledge_qa (sources available)", 0.5)
        else:
            return {
                "intent": "chat",
                "confidence": 0.5,
                "reason": "no matching intent and no sources available",
                "needs_retrieval": False,
                "needs_report": False,
                "needs_style": False,
                "hint": "请先上传或选择知识源，然后可以进行问答或生成汇报",
            }

    @staticmethod
    def _result(rule: Dict, reason: str, confidence: float) -> Dict[str, Any]:
        return {
            "intent": rule["intent"],
            "confidence": confidence,
            "reason": reason,
            "needs_retrieval": rule["needs_retrieval"],
            "needs_report": rule["needs_report"],
            "needs_style": rule["needs_style"],
        }


# 全局实例
intent_planner = IntentPlanner()
