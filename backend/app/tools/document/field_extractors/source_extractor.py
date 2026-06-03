"""
Source Extractor

从首页区块中提取来源（期刊/会议名）。
"""

import re
from typing import Dict, Any
from ...base import BaseTool, ToolResult


class SourceExtractorTool(BaseTool):
    """来源提取工具"""

    name = "source_extractor"
    description = "从首页区块中提取来源（期刊/会议名）"
    parameters = {
        "type": "object",
        "properties": {
            "sections": {
                "type": "object",
                "description": "首页区块"
            },
            "pdf_metadata": {
                "type": "object",
                "description": "PDF元数据"
            }
        },
        "required": ["sections"]
    }

    def execute(self, sections: Dict[str, Any], pdf_metadata: Dict = None) -> ToolResult:
        """
        执行来源提取

        Args:
            sections: 首页区块
            pdf_metadata: PDF元数据

        Returns:
            ToolResult: 提取结果
        """
        try:
            candidates = []

            # 1. 从 journal_header 提取
            journal_header = sections.get("journal_header", {})
            journal_text = journal_header.get("text", "")
            if journal_text:
                source = self._extract_from_journal_header(journal_text)
                if source:
                    candidates.append({
                        "value": source,
                        "source_type": "journal",
                        "evidence": journal_text,
                        "confidence": 0.9,
                    })

            # 2. 从 publisher_header 提取
            publisher_header = sections.get("publisher_header", {})
            publisher_text = publisher_header.get("text", "")
            if publisher_text:
                source = self._extract_from_publisher_header(publisher_text)
                if source:
                    candidates.append({
                        "value": source,
                        "source_type": "journal",
                        "evidence": publisher_text,
                        "confidence": 0.7,
                    })

            # 3. 从 PDF metadata 提取
            if pdf_metadata:
                subject = pdf_metadata.get("subject", "")
                if subject and self._is_journal_name(subject):
                    candidates.append({
                        "value": subject,
                        "source_type": "journal",
                        "evidence": "pdf_metadata",
                        "confidence": 0.8,
                    })

            # 4. 从 footer_metadata_block 提取
            footer_block = sections.get("footer_metadata_block", {})
            footer_text = footer_block.get("text", "")
            if footer_text:
                source = self._extract_from_footer(footer_text)
                if source:
                    candidates.append({
                        "value": source,
                        "source_type": "journal",
                        "evidence": footer_text,
                        "confidence": 0.75,
                    })

            # 选择置信度最高的候选
            if candidates:
                best = max(candidates, key=lambda x: x["confidence"])
                return ToolResult(
                    success=True,
                    data=best,
                    tool_name=self.name,
                )

            return ToolResult(
                success=True,
                data={"value": None, "source_type": None, "evidence": "", "confidence": 0.0},
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _extract_from_journal_header(self, text: str) -> str:
        """
        从期刊头部提取来源

        Args:
            text: 期刊头部文本

        Returns:
            str: 来源
        """
        # 移除 "Vol. XX, No. XX" 部分
        text = re.sub(r'Vol\.\s*\d+,\s*No\.\s*\d+', '', text)
        # 移除日期（如 "15 SEPTEMBER 2025" 或 "29 Dec 2025"）
        text = re.sub(r'\d{1,2}\s+[A-Z][a-z]+\s+\d{4}', '', text)
        text = re.sub(r'\d{1,2}\s+[A-Z]+\s+\d{4}', '', text)
        # 移除页码
        text = re.sub(r'pp\.\s*\d+', '', text)
        # 移除数字
        text = re.sub(r'\d+', '', text)
        # 移除斜杠和空格
        text = re.sub(r'\s*/\s*', '', text)
        # 移除 "VOL." 和 "NO."
        text = re.sub(r'VOL\.\s*', '', text, flags=re.IGNORECASE)
        text = re.sub(r'NO\.\s*', '', text, flags=re.IGNORECASE)
        # 移除月份缩写（如 "Dec"）
        months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
        for month in months:
            text = re.sub(rf'\b{month}\b', '', text, flags=re.IGNORECASE)
        # 移除首尾空白和逗号
        text = text.strip().strip(',')

        if text and len(text) > 3:
            return text

        return None

    def _extract_from_publisher_header(self, text: str) -> str:
        """
        从出版商头部提取来源

        Args:
            text: 出版商头部文本

        Returns:
            str: 来源
        """
        # 匹配期刊名（包含 "Journal" 或 "Transactions"）
        match = re.search(r'([\w\s]+(?:Journal|Transactions|Letters|Review)[\w\s]*)', text, re.IGNORECASE)
        if match:
            return match.group(1).strip()

        return None

    def _extract_from_footer(self, text: str) -> str:
        """
        从页脚提取来源

        Args:
            text: 页脚文本

        Returns:
            str: 来源
        """
        # 匹配期刊名（包含 "Journal" 或 "Transactions"）
        match = re.search(r'([\w\s]+(?:Journal|Transactions|Letters|Review)[\w\s]*)', text, re.IGNORECASE)
        if match:
            return match.group(1).strip()

        return None

    def _is_journal_name(self, text: str) -> bool:
        """
        检查是否是期刊名

        Args:
            text: 文本

        Returns:
            bool: 是否是期刊名
        """
        journal_keywords = [
            'journal', 'transactions', 'letters', 'review', 'proceedings',
            'communications', 'magazine', 'bulletin'
        ]

        text_lower = text.lower()
        return any(keyword in text_lower for keyword in journal_keywords)


# 创建全局实例
source_extractor_tool = SourceExtractorTool()
