"""
DOI Regex Extractor

使用正则表达式从PDF文本中提取DOI。
"""

import re
from typing import Dict, List, Any
from ..base import BaseTool, ToolResult


class DOIRegexExtractorTool(BaseTool):
    """DOI正则提取工具"""

    name = "doi_regex_extractor"
    description = "使用正则表达式从PDF文本中提取DOI"
    parameters = {
        "type": "object",
        "properties": {
            "text": {
                "type": "string",
                "description": "PDF文本"
            }
        },
        "required": ["text"]
    }

    # DOI正则表达式
    DOI_PATTERNS = [
        # 标准DOI格式（带DOI:前缀）
        r'(?i)doi[:\s]*(10\.\d{4,}/[^\s]+)',
        # DOI链接格式
        r'https?://doi\.org/(10\.\d{4,}/[^\s]+)',
        # DOI带括号
        r'\((10\.\d{4,}/[^\s]+)\)',
        # 纯DOI格式
        r'(10\.\d{4,}/[^\s]+)',
    ]

    def execute(self, text: str) -> ToolResult:
        """
        执行DOI提取

        Args:
            text: PDF文本

        Returns:
            ToolResult: 提取结果
        """
        try:
            # 查找所有DOI
            dois = []
            evidence = ""

            for pattern in self.DOI_PATTERNS:
                matches = re.findall(pattern, text, re.IGNORECASE)
                for match in matches:
                    # 清理DOI
                    doi = self._clean_doi(match)
                    if doi and doi not in dois:
                        dois.append(doi)
                        # 找到证据
                        evidence = self._find_evidence(text, doi)

            # 返回第一个找到的DOI
            doi = dois[0] if dois else ""

            return ToolResult(
                success=True,
                data={
                    "doi": {
                        "value": doi,
                        "evidence": evidence,
                        "confidence": 0.95 if doi else 0.0,
                    },
                    "all_dois": dois,
                },
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _clean_doi(self, doi: str) -> str:
        """
        清理DOI

        Args:
            doi: 原始DOI

        Returns:
            str: 清理后的DOI
        """
        # 移除首尾空白
        doi = doi.strip()

        # 移除末尾的标点符号
        doi = doi.rstrip('.,;:')

        # 移除末尾的括号
        doi = doi.rstrip(')')

        # 验证DOI格式
        if re.match(r'^10\.\d{4,}/', doi):
            return doi

        return ""

    def _find_evidence(self, text: str, doi: str) -> str:
        """
        查找DOI的证据上下文

        Args:
            text: 文本
            doi: DOI

        Returns:
            str: 证据上下文
        """
        # 查找DOI在文本中的位置
        index = text.find(doi)
        if index == -1:
            return ""

        # 获取前后各50个字符
        start = max(0, index - 50)
        end = min(len(text), index + len(doi) + 50)

        return text[start:end]


# 创建全局实例
doi_regex_extractor_tool = DOIRegexExtractorTool()
