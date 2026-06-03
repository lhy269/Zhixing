"""
Tags Extractor

从首页区块中提取标签。
"""

import re
from typing import Dict, Any, List
from ...base import BaseTool, ToolResult


class TagsExtractorTool(BaseTool):
    """标签提取工具"""

    name = "tags_extractor"
    description = "从首页区块中提取标签"
    parameters = {
        "type": "object",
        "properties": {
            "sections": {
                "type": "object",
                "description": "首页区块"
            },
            "title": {
                "type": "string",
                "description": "标题"
            },
            "abstract": {
                "type": "string",
                "description": "摘要"
            }
        },
        "required": ["sections"]
    }

    def execute(self, sections: Dict[str, Any], title: str = "", abstract: str = "") -> ToolResult:
        """
        执行标签提取

        Args:
            sections: 首页区块
            title: 标题
            abstract: 摘要

        Returns:
            ToolResult: 提取结果
        """
        try:
            tags = []

            # 1. 优先提取 Keywords / Index Terms
            keywords_block = sections.get("keywords_block", {})
            keywords_text = keywords_block.get("text", "")

            if keywords_text:
                tags = self._extract_keywords(keywords_text)

            # 2. 如果没有关键词，从 article_info_block 提取
            if not tags:
                article_info_block = sections.get("article_info_block", {})
                info_text = article_info_block.get("text", "")
                if info_text:
                    tags = self._extract_keywords(info_text)

            # 3. 如果还是没有，用 title + abstract 生成标签
            if not tags and (title or abstract):
                tags = self._generate_tags(title, abstract)

            # 限制标签数量
            if len(tags) > 8:
                tags = tags[:8]

            return ToolResult(
                success=True,
                data={
                    "value": tags,
                    "evidence": keywords_text if keywords_text else "generated",
                    "confidence": 0.9 if keywords_text else 0.6,
                },
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _extract_keywords(self, text: str) -> List[str]:
        """
        从文本中提取关键词

        Args:
            text: 文本

        Returns:
            List[str]: 关键词列表
        """
        # 移除 "Keywords:" 或 "Index Terms:" 前缀
        text = re.sub(r'^Keywords?\s*[:\-]?\s*', '', text, flags=re.IGNORECASE)
        text = re.sub(r'^Index\s+Terms\s*[:\-]?\s*', '', text, flags=re.IGNORECASE)

        # 分割关键词（按逗号、分号或换行）
        keywords = re.split(r'[,;\n]', text)

        # 清理关键词
        cleaned_keywords = []
        for keyword in keywords:
            keyword = keyword.strip()
            if keyword and len(keyword) > 2:
                cleaned_keywords.append(keyword)

        return cleaned_keywords

    def _generate_tags(self, title: str, abstract: str) -> List[str]:
        """
        从标题和摘要生成标签

        Args:
            title: 标题
            abstract: 摘要

        Returns:
            List[str]: 标签列表
        """
        tags = []

        # 技术关键词映射
        tech_keywords = {
            'distributed acoustic sensing': 'DAS',
            'distributed optical fiber sensing': 'DOFS',
            'fiber-optic': 'fiber-optic',
            'optical fiber': 'optical fiber',
            'open-set': 'open-set recognition',
            'semi-supervised': 'semi-supervised learning',
            'multi-task': 'multi-task learning',
            'deep learning': 'deep learning',
            'neural network': 'neural network',
            'fault detection': 'fault detection',
            'intrusion detection': 'intrusion detection',
            'event recognition': 'event recognition',
            'classification': 'classification',
            'railway': 'railway',
            'conveyor': 'conveyor',
            'phi-otdr': 'phi-OTDR',
            'otdr': 'OTDR',
        }

        text = (title + ' ' + abstract).lower()

        for keyword, tag in tech_keywords.items():
            if keyword in text:
                tags.append(tag)

        return tags


# 创建全局实例
tags_extractor_tool = TagsExtractorTool()
