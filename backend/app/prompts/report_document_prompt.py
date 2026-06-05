"""
ReportDocument Prompt

汇报文档生成提示词模板。
"""


def build_report_document_prompt(
    workspace_summary: str,
    paper_notes_summary: str,
    task_plan_summary: str,
    code_plan_summary: str,
    template_headings: list = None,
    title: str = "项目汇报",
    requirements: str = "",
) -> str:
    """
    构建汇报文档生成提示词

    Args:
        workspace_summary: 工作区摘要
        paper_notes_summary: 论文笔记摘要
        task_plan_summary: 任务计划摘要
        code_plan_summary: 代码规划摘要
        template_headings: 模板标题结构
        title: 文档标题
        requirements: 额外需求

    Returns:
        str: 提示词
    """
    parts = [
        f"你是一个学术研究汇报文档撰写专家。请根据以下项目信息，生成一份结构清晰、内容完整的汇报文档。",
        f"\n## 文档标题\n{title}",
        "\n## 项目状态",
        f"\n{workspace_summary}",
        "\n## 论文笔记摘要",
        f"\n{paper_notes_summary}",
        "\n## 任务计划",
        f"\n{task_plan_summary}",
        "\n## 代码规划",
        f"\n{code_plan_summary}",
    ]

    if template_headings:
        parts.append("\n## 模板结构")
        parts.append("\n请按照以下模板结构生成文档：")
        for h in template_headings:
            parts.append(f"\n### {h.get('text', '')}")
            for child in h.get('children', []):
                parts.append(f"- {child.get('text', '')}")

    if requirements:
        parts.append(f"\n## 额外需求\n{requirements}")

    parts.extend([
        "\n## 生成要求",
        "\n请生成分章节的汇报内容，要求：",
        "1. 每个章节有清晰的标题和内容",
        "2. 内容要基于提供的项目信息，不要编造",
        "3. 语言要专业、简洁、有条理",
        "4. 重点突出研究方法、实验结果和创新点",
        "\n请用 JSON 格式返回结果，格式如下：",
        """
```json
{
  "title": "汇报文档标题",
  "sections": [
    {
      "heading": "章节标题",
      "content": "章节内容（支持 Markdown 格式）"
    }
  ]
}
```""",
    ])

    return "\n".join(parts)


def format_workspace_summary(workspace) -> str:
    """
    格式化工作区摘要

    Args:
        workspace: Workspace 对象

    Returns:
        str: 格式化后的摘要
    """
    parts = [f"**{workspace.name}**"]

    if workspace.description:
        parts.append(f"\n{workspace.description}")
    if workspace.goal:
        parts.append(f"\n**目标**：{workspace.goal}")
    if workspace.current_progress:
        parts.append(f"\n**当前进展**：{workspace.current_progress}")
    if workspace.constraints:
        parts.append(f"\n**约束条件**：{workspace.constraints}")
    if workspace.next_plan:
        parts.append(f"\n**下一步计划**：{workspace.next_plan}")

    return "\n".join(parts)
