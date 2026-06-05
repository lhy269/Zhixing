"""
CodePlan Prompt

代码规划提示词模板。
"""


def build_code_plan_prompt(
    task_plan_summary: str,
    code_context_summary: str,
    requirements: str = "",
) -> str:
    """
    构建代码规划提示词

    Args:
        task_plan_summary: 任务计划摘要
        code_context_summary: 代码上下文摘要
        requirements: 额外需求

    Returns:
        str: 提示词
    """
    parts = [
        "你是一个代码架构师。请根据以下任务计划和代码上下文，生成详细的代码规划。",
        "\n## 任务计划",
        f"\n{task_plan_summary}",
        "\n## 代码上下文",
        f"\n{code_context_summary}",
    ]

    if requirements:
        parts.append(f"\n## 额外需求\n{requirements}")

    parts.extend([
        "\n## 规划要求",
        "\n请生成：",
        "1. **文件级修改建议**：需要创建、修改或删除的文件",
        "2. **实现步骤**：按顺序的实现步骤",
        "3. **Claude Code 提示词**：可直接复制到 Claude Code 的任务描述",
        "4. **Cursor 提示词**：可直接复制到 Cursor 的任务描述",
        "\n请用 JSON 格式返回结果，格式如下：",
        """
```json
{
  "title": "代码规划标题",
  "description": "规划描述",
  "file_suggestions": [
    {
      "file_path": "backend/app/models/xxx.py",
      "action": "create",
      "description": "创建 XXX 模型",
      "key_changes": ["添加字段 A", "添加字段 B"]
    }
  ],
  "implementation_steps": [
    {
      "step_number": 1,
      "title": "步骤标题",
      "description": "步骤描述",
      "files_involved": ["file1.py", "file2.py"]
    }
  ],
  "claude_code_prompt": "Claude Code 提示词内容",
  "cursor_prompt": "Cursor 提示词内容"
}
```""",
    ])

    return "\n".join(parts)


def format_task_plan_summary(task_plan, task_items: list) -> str:
    """
    格式化任务计划摘要

    Args:
        task_plan: TaskPlan 对象
        task_items: TaskItem 列表

    Returns:
        str: 格式化后的摘要
    """
    parts = [f"**{task_plan.title}**"]

    if task_plan.description:
        parts.append(f"\n{task_plan.description}")

    if task_items:
        parts.append("\n### 任务列表")
        for item in task_items:
            parts.append(f"\n{item.order_index + 1}. **{item.title}**")
            if item.description:
                parts.append(f"   - 描述：{item.description}")
            if item.input_info:
                parts.append(f"   - 输入：{item.input_info}")
            if item.output_info:
                parts.append(f"   - 输出：{item.output_info}")

    return "\n".join(parts)


def format_code_context_summary(code_context) -> str:
    """
    格式化代码上下文摘要

    Args:
        code_context: CodeContext 对象

    Returns:
        str: 格式化后的摘要
    """
    parts = [f"**{code_context.title}**"]

    if code_context.description:
        parts.append(f"\n{code_context.description}")

    if code_context.directory_tree:
        parts.append(f"\n### 目录树\n```\n{code_context.directory_tree}\n```")

    if code_context.analysis_result:
        analysis = code_context.analysis_result
        if analysis.get("architecture"):
            parts.append(f"\n### 架构\n{analysis['architecture']}")
        if analysis.get("modules"):
            parts.append("\n### 模块")
            for m in analysis["modules"][:5]:
                parts.append(f"- **{m.get('name', '')}**: {m.get('description', '')}")

    return "\n".join(parts)
