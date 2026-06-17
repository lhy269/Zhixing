"""
Memory Update Policy

控制 Memory 提取的触发时机，不每轮对话都抽取。
"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)

# 触发 memory 提取的节点
EXTRACTION_TRIGGERS = {
    "user_confirms_decision",      # 用户确认一个决策
    "report_generated",            # 报告生成完成
    "project_alignment_completed", # 项目对齐完成
    "task_plan_confirmed",         # 任务计划确认
    "writing_sample_uploaded",     # 用户上传写作样例
}

# 不应触发提取的操作
SKIP_TRIGGERS = {
    "simple_crud",                 # 简单 CRUD
    "paper_search",                # 文献搜索
    "pdf_upload",                  # PDF 上传
    "chat",                        # 普通聊天
    "paper_index",                 # 论文索引
}


class MemoryUpdatePolicy:
    """
    判断当前事件是否应触发 Memory 提取。
    """

    @staticmethod
    def should_extract(trigger_event: str) -> bool:
        """
        是否应在此事件触发 memory 提取。

        Args:
            trigger_event: 触发事件名称

        Returns:
            bool
        """
        if trigger_event in SKIP_TRIGGERS:
            return False
        if trigger_event in EXTRACTION_TRIGGERS:
            logger.info(f"Memory extraction triggered by: {trigger_event}")
            return True
        # 未在白名单中的事件默认不提取
        return False

    @staticmethod
    def should_update_memory(
        memory_type: str,
        current_confidence: float,
        new_confidence: float,
    ) -> bool:
        """
        是否应更新已有 memory。

        规则：
        - 新置信度高于旧置信度 → 更新
        - 旧置信度太低 + 新证据明确 → 更新
        - 用户确认的 memory 不自动覆盖
        """
        if new_confidence > current_confidence + 0.1:
            return True
        if current_confidence < 0.3 and new_confidence > 0.5:
            return True
        return False
