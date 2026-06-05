"""
TaskPlan Prompt

任务拆解提示词模板。
"""


def build_task_plan_prompt(
    workspace_goal: str,
    current_progress: str,
    constraints: str,
    next_plan: str,
    alignment_summary: str = "",
) -> str:
    """
    构建任务拆解提示词

    Args:
        workspace_goal: 项目目标
        current_progress: 当前进展
        constraints: 约束条件
        next_plan: 下一步计划
        alignment_summary: 项目对齐摘要

    Returns:
        str: 提示词
    """
    parts = [
        "你是一个学术研究项目管理专家。请根据以下项目状态，将项目拆解为可执行的任务列表。",
        "\n## 项目状态",
        f"\n**项目目标**：{workspace_goal}",
        f"\n**当前进展**：{current_progress}",
        f"\n**约束条件**：{constraints}",
        f"\n**下一步计划**：{next_plan}",
    ]

    if alignment_summary:
        parts.append(f"\n## 项目对齐分析\n{alignment_summary}")

    parts.extend([
        "\n## 拆解要求",
        "\n请将项目拆解为 3-7 个具体任务，每个任务要求：",
        "1. 任务标题简洁明确",
        "2. 任务描述详细说明做什么",
        "3. 明确输入信息（需要什么）",
        "4. 明确输出信息（产出什么）",
        "5. 识别可能的风险",
        "6. 定义验收标准",
        "7. 标注优先级（high/medium/low）",
        "\n请用 JSON 格式返回结果，格式如下：",
        """
```json
{
  "title": "任务计划标题",
  "description": "任务计划描述",
  "items": [
    {
      "title": "任务1标题",
      "description": "任务1详细描述",
      "input_info": "需要的输入信息",
      "output_info": "期望的输出结果",
      "risks": "可能的风险",
      "acceptance_criteria": "验收标准",
      "priority": "high"
    }
  ]
}
```""",
    ])

    return "\n".join(parts)
