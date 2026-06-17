"""
Work Notes Structurer Prompt

将用户粗略工作描述结构化为 JSON，便于报告生成时按维度组织。
"""


WORK_NOTES_STRUCTURER_PROMPT = """你是一个技术汇报助手。请将用户的工作描述结构化为 JSON。

## 用户工作描述

{work_notes}

## 输出格式

请只返回 JSON，不要返回其他内容：

```json
{{
  "reading": ["读过的论文/材料名称"],
  "implementation": ["完成的技术实现工作"],
  "evaluation": ["完成的评估/测试/度量工作"],
  "findings": ["发现的结论/现象/问题"],
  "next_plan": ["下一步计划"],
  "risks": ["识别到的风险/瓶颈"],
  "missing_information": ["需要用户补充的信息"]
}}
```

## 规则

1. 保持原始信息完整，不要遗漏
2. 专业化表述但不要虚构
3. 用户没提到的数组留空 []
4. 只有用户明确说"读了"或提到论文/材料时才填充 reading
5. 用户描述太少时，在 missing_information 中列出需要补充的问题
"""
