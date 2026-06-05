"""
CodeContext Prompt

代码上下文分析提示词模板。
"""


def build_code_context_prompt(
    title: str,
    directory_tree: str,
    key_files_content: str,
    description: str = "",
) -> str:
    """
    构建代码上下文分析提示词

    Args:
        title: 上下文标题
        directory_tree: 目录树
        key_files_content: 关键文件内容
        description: 用户描述

    Returns:
        str: 提示词
    """
    parts = [
        "你是一个代码架构分析专家。请根据以下代码目录结构和关键文件内容，分析项目的架构和设计。",
        f"\n## 项目标题\n{title}",
        f"\n## 目录树\n```\n{directory_tree}\n```",
    ]

    if key_files_content:
        parts.append(f"\n## 关键文件内容\n{key_files_content}")

    if description:
        parts.append(f"\n## 用户描述\n{description}")

    parts.extend([
        "\n## 分析要求",
        "\n请从以下维度进行分析：",
        "1. **架构分析**：整体架构风格（MVC、分层、微服务等）",
        "2. **模块职责**：每个主要模块/目录的职责",
        "3. **依赖关系**：模块之间的依赖关系",
        "4. **关键模式**：使用的设计模式或架构模式",
        "5. **建议**：改进建议或注意事项",
        "\n请用 JSON 格式返回结果，格式如下：",
        """
```json
{
  "architecture": "整体架构描述",
  "modules": [
    {"name": "模块名", "description": "职责描述"}
  ],
  "dependencies": ["依赖关系描述"],
  "key_patterns": ["使用的设计模式"],
  "suggestions": ["改进建议"]
}
```""",
    ])

    return "\n".join(parts)
