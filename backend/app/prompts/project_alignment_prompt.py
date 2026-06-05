"""
ProjectAlignment Prompt

项目状态对齐提示词模板。
"""


def build_project_alignment_prompt(
    workspace_goal: str,
    current_progress: str,
    constraints: str,
    next_plan: str,
    paper_notes_summary: str,
) -> str:
    """
    构建项目状态对齐提示词

    Args:
        workspace_goal: 项目目标
        current_progress: 当前进展
        constraints: 约束条件
        next_plan: 下一步计划
        paper_notes_summary: 论文笔记摘要

    Returns:
        str: 提示词
    """
    return f"""你是一个学术研究项目顾问。请根据以下项目状态和相关论文笔记，分析项目对齐情况。

## 项目状态

**项目目标**：{workspace_goal}

**当前进展**：{current_progress}

**约束条件**：{constraints}

**下一步计划**：{next_plan}

## 相关论文笔记

{paper_notes_summary}

## 分析要求

请从以下五个维度进行分析：

1. **可借鉴点**：从论文中可以借鉴的方法、思路、技术
2. **不适合点**：论文中不适合当前项目的方法或方向
3. **扩展方向**：基于论文可以扩展的研究方向
4. **风险**：当前项目可能面临的风险和挑战
5. **优先级**：建议的优先级排序

请用 JSON 格式返回结果，格式如下：

```json
{{
  "reference_points": [
    {{"title": "可借鉴点1", "description": "详细描述", "source_papers": ["论文1", "论文2"]}}
  ],
  "non_applicable": [
    {{"title": "不适合点1", "description": "详细描述", "source_papers": ["论文1"]}}
  ],
  "extension_directions": [
    {{"title": "扩展方向1", "description": "详细描述", "source_papers": ["论文1"]}}
  ],
  "risks": [
    {{"title": "风险1", "description": "详细描述", "source_papers": []}}
  ],
  "priorities": [
    {{"title": "优先级1", "description": "详细描述", "source_papers": []}}
  ],
  "overall_summary": "总体摘要"
}}
```"""


def format_paper_notes_summary(paper_notes: list) -> str:
    """
    格式化论文笔记摘要

    Args:
        paper_notes: 论文笔记列表

    Returns:
        str: 格式化后的摘要
    """
    if not paper_notes:
        return "暂无论文笔记"

    parts = []
    for i, note in enumerate(paper_notes, 1):
        part = f"### 论文 {i}: {note.get('title', '未知标题')}"

        if note.get('problem'):
            part += f"\n- 研究问题：{note['problem']}"
        if note.get('method'):
            part += f"\n- 核心方法：{note['method']}"
        if note.get('contribution'):
            part += f"\n- 主要贡献：{note['contribution']}"
        if note.get('results'):
            part += f"\n- 实验结果：{note['results']}"
        if note.get('limitations'):
            part += f"\n- 局限性：{note['limitations']}"

        parts.append(part)

    return "\n\n".join(parts)
