"""
Paper QA Prompt

论文问答提示词模板。
"""


def build_paper_qa_prompt(
    paper_title: str,
    question: str,
    context: str,
    note_summary: str = "",
) -> str:
    """
    构建论文问答提示词

    Args:
        paper_title: 论文标题
        question: 用户问题
        context: 检索到的上下文
        note_summary: PaperNote 摘要

    Returns:
        str: 提示词
    """
    parts = [
        "你是一个学术论文问答助手。请根据以下论文内容回答用户的问题。",
        f"\n论文标题：{paper_title}",
        f"\n{context}",
    ]

    if note_summary:
        parts.append(f"\n论文笔记摘要：\n{note_summary}")

    parts.extend([
        f"\n用户问题：{question}",
        "\n请根据上述内容回答问题。要求：",
        "1. 回答要简洁、准确、有条理",
        "2. 如果内容中没有相关信息，请明确说明证据不足",
        "3. 引用具体内容时，请注明来源（片段编号和页码）",
    ])

    return "\n".join(parts)
