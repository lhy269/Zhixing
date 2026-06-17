"""
Intent Router

意图识别模块，根据用户输入识别意图。
"""

import re
from typing import Dict, List
from ..core.llm import llm_client


class IntentRouter:
    """意图路由器"""

    # 意图规则
    RULES = {
        "paper_search": {
            "keywords": ["搜索", "查找", "找论文", "找文献", "search", "find", "论文", "文献"],
            "description": "搜索论文",
            "skill": None,
        },
        "arxiv_search": {
            "keywords": ["arxiv", "预印本", "preprint"],
            "description": "搜索 arXiv 预印本",
            "skill": None,
        },
        "pdf_upload": {
            "keywords": ["上传", "解析PDF", "upload", "parse", "pdf"],
            "description": "上传并解析 PDF",
            "skill": None,
        },
        "paper_index": {
            "keywords": ["索引", "index", "向量化", "embed", "切分", "chunk"],
            "description": "论文索引",
            "skill": None,
        },
        "paper_qa": {
            "keywords": ["讲什么", "解释", "explain", "what is", "内容", "摘要", "问答", "question"],
            "description": "论文问答",
            "skill": "paper_qa",
        },
        "task_planning": {
            "keywords": ["拆解", "任务", "下一步", "task", "plan", "计划"],
            "description": "任务拆解",
            "skill": None,
        },
        "code_planning": {
            "keywords": ["代码", "修改", "怎么改", "code", "implement", "实现"],
            "description": "代码规划",
            "skill": None,
        },
        "report_generation": {
            "keywords": ["汇报", "报告", "report", "生成", "generate", "周报"],
            "description": "生成汇报文档",
            "skill": "report_writing",
        },
        "project_alignment": {
            "keywords": ["对齐", "分析项目", "alignment", "可借鉴", "风险"],
            "description": "项目状态对齐",
            "skill": "project_alignment",
        },
    }

    def identify(self, message: str) -> str:
        """
        识别用户意图

        Args:
            message: 用户输入

        Returns:
            str: 意图名称
        """
        message_lower = message.lower()

        # 规则匹配
        for intent, config in self.RULES.items():
            for keyword in config["keywords"]:
                if keyword in message_lower:
                    return intent

        # 默认为普通聊天
        return "chat"

    def identify_with_confidence(self, message: str) -> Dict[str, any]:
        """
        识别用户意图（带置信度）

        Args:
            message: 用户输入

        Returns:
            Dict: 包含意图和置信度
        """
        message_lower = message.lower()

        # 规则匹配
        for intent, config in self.RULES.items():
            for keyword in config["keywords"]:
                if keyword in message_lower:
                    return {
                        "intent": intent,
                        "confidence": 0.9,
                        "matched_keyword": keyword,
                        "description": config["description"],
                    }

        # 默认为普通聊天
        return {
            "intent": "chat",
            "confidence": 0.5,
            "matched_keyword": None,
            "description": "普通聊天",
        }

    def identify_with_llm(self, message: str) -> Dict[str, any]:
        """
        使用 LLM 识别意图（更准确）

        Args:
            message: 用户输入

        Returns:
            Dict: 包含意图和置信度
        """
        prompt = f"""根据用户输入判断意图。

用户输入：{message}

可选意图：
- paper_search：搜索论文
- arxiv_search：搜索 arXiv 预印本
- pdf_upload：上传并解析 PDF
- paper_qa：论文问答
- task_planning：任务拆解
- code_planning：代码规划
- report_generation：生成汇报文档
- chat：普通聊天

请只返回意图名称，不要返回其他内容。"""

        try:
            intent = llm_client.chat(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=20,
                temperature=0.1,
            )

            # 清理响应
            intent = intent.strip().lower()

            # 验证意图
            valid_intents = list(self.RULES.keys()) + ["chat"]
            if intent in valid_intents:
                return {
                    "intent": intent,
                    "confidence": 0.85,
                    "matched_keyword": "llm",
                    "description": self.RULES.get(intent, {}).get("description", "普通聊天"),
                }

        except Exception as e:
            pass

        # 默认为规则匹配
        return self.identify_with_confidence(message)


# 创建全局实例
intent_router = IntentRouter()
