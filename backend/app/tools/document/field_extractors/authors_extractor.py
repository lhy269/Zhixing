"""
Authors Extractor

从首页区块中提取作者。
"""

import re
from typing import Dict, Any, List
from ...base import BaseTool, ToolResult


class AuthorsExtractorTool(BaseTool):
    """作者提取工具"""

    name = "authors_extractor"
    description = "从首页区块中提取作者"
    parameters = {
        "type": "object",
        "properties": {
            "sections": {
                "type": "object",
                "description": "首页区块"
            }
        },
        "required": ["sections"]
    }

    def execute(self, sections: Dict[str, Any]) -> ToolResult:
        """
        执行作者提取

        Args:
            sections: 首页区块

        Returns:
            ToolResult: 提取结果
        """
        try:
            author_block = sections.get("author_block", {})
            author_text = author_block.get("text", "")
            author_lines = author_block.get("lines", [])

            if not author_text:
                return ToolResult(
                    success=True,
                    data={"value": [], "evidence": "", "confidence": 0.0},
                    tool_name=self.name,
                )

            # 合并换行
            merged_text = ' '.join(author_lines)

            # 清理文本
            cleaned_text = self._clean_author_text(merged_text)

            # 解析作者
            authors = self._parse_authors(cleaned_text)

            # 验证作者
            valid_authors = self._validate_authors(authors)

            if valid_authors:
                return ToolResult(
                    success=True,
                    data={
                        "value": valid_authors,
                        "evidence": author_text,
                        "confidence": 0.9 if len(valid_authors) > 1 else 0.7,
                    },
                    tool_name=self.name,
                )

            return ToolResult(
                success=True,
                data={"value": [], "evidence": "", "confidence": 0.0},
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _clean_author_text(self, text: str) -> str:
        """
        清理作者文本

        Args:
            text: 作者文本

        Returns:
            str: 清理后的文本
        """
        # 移除上标字母（如 a, b, c）
        text = re.sub(r'\s+[a-z]\s*$', '', text)
        text = re.sub(r'\s+[a-z],', ',', text)
        text = re.sub(r'\s+[a-z]\s+', ' ', text)

        # 移除通讯作者符号
        text = text.replace('*', '')
        text = text.replace('†', '')
        text = text.replace('‡', '')

        # 移除问号
        text = text.replace('?', '')

        # 移除数字（如 1,2）
        text = re.sub(r'\d+', '', text)

        # 移除 "and" 和 "And" 连接词
        text = re.sub(r'\b[Aa]nd\b', ',', text)

        # 移除 Member, IEEE
        text = re.sub(r',?\s*Member\s*,?\s*IEEE', '', text)

        # 移除首尾空白和逗号
        text = text.strip().strip(',')

        return text

    def _parse_authors(self, text: str) -> List[str]:
        """
        解析作者列表

        Args:
            text: 作者文本

        Returns:
            List[str]: 作者列表
        """
        # 分割作者
        authors = [author.strip() for author in text.split(',')]

        # 过滤掉太短的项
        authors = [author for author in authors if len(author) > 2]

        return authors

    def _validate_authors(self, authors: List[str]) -> List[str]:
        """
        验证作者列表

        Args:
            authors: 作者列表

        Returns:
            List[str]: 有效的作者列表
        """
        valid_authors = []

        # 非人名关键词
        non_name_keywords = [
            'university', 'institute', 'college', 'school', 'department',
            'laboratory', 'center', 'centre', 'academy', 'china',
            'email', 'corresponding', 'author', 'contributed'
        ]

        for author in authors:
            author_lower = author.lower()

            # 跳过 "And" 或 "and"
            if author_lower in ['and', 'or']:
                continue

            # 跳过包含非人名关键词的项
            if any(keyword in author_lower for keyword in non_name_keywords):
                continue

            # 检查是否像人名（首字母大写或全大写）
            if (re.match(r'^[A-Z][a-z]+(?: [A-Z][a-z]+)+', author) or
                re.match(r'^[A-Z]+(?: [A-Z]+)+', author)):
                # 转换为首字母大写格式
                author = author.title()
                valid_authors.append(author)

        return valid_authors


# 创建全局实例
authors_extractor_tool = AuthorsExtractorTool()
