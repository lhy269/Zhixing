"""
Memory Extraction Prompt

记忆提取提示词模板。
"""


def build_memory_extraction_prompt(
    conversation_history: str,
    task_summary: str = "",
    workspace_goal: str = "",
) -> str:
    """
    构建记忆提取提示词

    Args:
        conversation_history: 对话历史
        task_summary: 任务摘要
        workspace_goal: 项目目标

    Returns:
        str: 提示词
    """
    parts = [
        "你是一个记忆提取专家。请从以下对话和任务中提取关键信息，用于长期记忆。",
        "\n## 对话历史",
        f"\n{conversation_history}",
    ]

    if task_summary:
        parts.append(f"\n## 任务摘要\n{task_summary}")

    if workspace_goal:
        parts.append(f"\n## 项目目标\n{workspace_goal}")

    parts.extend([
        "\n## 提取要求",
        "\n请提取以下类型的信息：",
        "1. **MemoryEvent（项目关键事件）**：",
        "   - decision: 重要决策",
        "   - insight: 关键洞察",
        "   - issue: 遇到的问题",
        "   - milestone: 里程碑",
        "2. **UserMemory（用户偏好）**：",
        "   - preference: 用户偏好",
        "   - style: 写作风格",
        "   - habit: 工作习惯",
        "   - expertise: 专业领域",
        "\n请用 JSON 格式返回结果，格式如下：",
        """
```json
{
  "memory_events": [
    {
      "event_type": "decision",
      "title": "事件标题",
      "content": "事件内容",
      "importance": 0.8,
      "confidence": 0.9,
      "tags": ["标签1", "标签2"]
    }
  ],
  "user_memories": [
    {
      "memory_type": "preference",
      "content": "用户偏好内容",
      "confidence": 0.7
    }
  ]
}
```""",
    ])

    return "\n".join(parts)
