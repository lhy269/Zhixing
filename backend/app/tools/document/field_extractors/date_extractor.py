"""
Date Extractor

从首页区块中提取发布日期。
"""

import re
from typing import Dict, Any
from ...base import BaseTool, ToolResult


class DateExtractorTool(BaseTool):
    """日期提取工具"""

    name = "date_extractor"
    description = "从首页区块中提取发布日期"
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

    # 月份映射
    MONTHS = {
        'january': '01', 'february': '02', 'march': '03', 'april': '04',
        'may': '05', 'june': '06', 'july': '07', 'august': '08',
        'september': '09', 'october': '10', 'november': '11', 'december': '12',
        'jan': '01', 'feb': '02', 'mar': '03', 'apr': '04',
        'jun': '06', 'jul': '07', 'aug': '08', 'sep': '09', 'oct': '10', 'nov': '11', 'dec': '12',
    }

    def execute(self, sections: Dict[str, Any], pdf_metadata: Dict = None) -> ToolResult:
        """
        执行日期提取

        Args:
            sections: 首页区块
            pdf_metadata: PDF元数据

        Returns:
            ToolResult: 提取结果
        """
        try:
            candidates = []

            # 1. 从 article_info_block 提取
            article_info_block = sections.get("article_info_block", {})
            info_text = article_info_block.get("text", "")
            if info_text:
                date_result = self._extract_from_article_info(info_text)
                if date_result:
                    candidates.append(date_result)

            # 2. 从 footer_metadata_block 提取
            footer_block = sections.get("footer_metadata_block", {})
            footer_text = footer_block.get("text", "")
            if footer_text:
                date_result = self._extract_from_footer(footer_text)
                if date_result:
                    candidates.append(date_result)

            # 3. 从 journal_header 提取
            journal_header = sections.get("journal_header", {})
            journal_text = journal_header.get("text", "")
            if journal_text:
                date_result = self._extract_from_journal_header(journal_text)
                if date_result:
                    candidates.append(date_result)

            # 4. 从 PDF metadata 提取
            if pdf_metadata:
                creation_date = pdf_metadata.get("creation_date", "")
                if creation_date:
                    date_result = self._parse_pdf_date(creation_date)
                    if date_result:
                        candidates.append({
                            "value": date_result,
                            "date_type": "creation_date",
                            "evidence": "pdf_metadata",
                            "confidence": 0.6,
                        })

            # 选择置信度最高的候选
            if candidates:
                # 优先选择 Available online
                for candidate in candidates:
                    if candidate.get("date_type") == "available_online":
                        return ToolResult(
                            success=True,
                            data=candidate,
                            tool_name=self.name,
                        )

                # 否则选择置信度最高的
                best = max(candidates, key=lambda x: x["confidence"])
                return ToolResult(
                    success=True,
                    data=best,
                    tool_name=self.name,
                )

            return ToolResult(
                success=True,
                data={"value": None, "date_type": None, "evidence": "", "confidence": 0.0},
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _extract_from_article_info(self, text: str) -> Dict[str, Any]:
        """
        从文章信息中提取日期

        Args:
            text: 文章信息文本

        Returns:
            Dict: 日期结果
        """
        # 匹配 "Available online X Month Year"
        match = re.search(r'Available\s+online\s+(\d+)\s+(\w+)\s+(\d{4})', text, re.IGNORECASE)
        if match:
            day = match.group(1)
            month_str = match.group(2).lower()
            year = match.group(3)
            month = self.MONTHS.get(month_str, '01')
            return {
                "value": f"{year}-{month}-{day.zfill(2)}",
                "date_type": "available_online",
                "evidence": text,
                "confidence": 0.95,
            }

        # 匹配 "Date of publication X Month Year"
        match = re.search(r'Date\s+of\s+publication\s+(\d+)\s+(\w+)\s+(\d{4})', text, re.IGNORECASE)
        if match:
            day = match.group(1)
            month_str = match.group(2).lower()
            year = match.group(3)
            month = self.MONTHS.get(month_str, '01')
            return {
                "value": f"{year}-{month}-{day.zfill(2)}",
                "date_type": "date_of_publication",
                "evidence": text,
                "confidence": 0.9,
            }

        # 匹配 "Published online X Month Year"
        match = re.search(r'Published\s+online\s+(\d+)\s+(\w+)\s+(\d{4})', text, re.IGNORECASE)
        if match:
            day = match.group(1)
            month_str = match.group(2).lower()
            year = match.group(3)
            month = self.MONTHS.get(month_str, '01')
            return {
                "value": f"{year}-{month}-{day.zfill(2)}",
                "date_type": "published_online",
                "evidence": text,
                "confidence": 0.9,
            }

        # 匹配 "Accepted X Month Year"
        match = re.search(r'Accepted\s+(\d+)\s+(\w+)\s+(\d{4})', text, re.IGNORECASE)
        if match:
            day = match.group(1)
            month_str = match.group(2).lower()
            year = match.group(3)
            month = self.MONTHS.get(month_str, '01')
            return {
                "value": f"{year}-{month}-{day.zfill(2)}",
                "date_type": "accepted_date",
                "evidence": text,
                "confidence": 0.7,
            }

        return None

    def _extract_from_footer(self, text: str) -> Dict[str, Any]:
        """
        从页脚中提取日期

        Args:
            text: 页脚文本

        Returns:
            Dict: 日期结果
        """
        # 匹配 "Month Year" 格式
        match = re.search(r'(\w+)\s+(\d{4})', text)
        if match:
            month_str = match.group(1).lower()
            year = match.group(2)
            if month_str in self.MONTHS:
                month = self.MONTHS[month_str]
                return {
                    "value": f"{year}-{month}",
                    "date_type": "issue_date",
                    "evidence": text,
                    "confidence": 0.8,
                }

        return None

    def _extract_from_journal_header(self, text: str) -> Dict[str, Any]:
        """
        从期刊头部提取日期

        Args:
            text: 期刊头部文本

        Returns:
            Dict: 日期结果
        """
        # 匹配 "15 SEPTEMBER 2025" 格式
        match = re.search(r'(\d{1,2})\s+(\w+)\s+(\d{4})', text)
        if match:
            day = match.group(1)
            month_str = match.group(2).lower()
            year = match.group(3)
            if month_str in self.MONTHS:
                month = self.MONTHS[month_str]
                return {
                    "value": f"{year}-{month}-{day.zfill(2)}",
                    "date_type": "issue_date",
                    "evidence": text,
                    "confidence": 0.8,
                }

        return None

    def _parse_pdf_date(self, date_str: str) -> str:
        """
        解析PDF日期格式

        Args:
            date_str: PDF日期字符串

        Returns:
            str: 解析后的日期
        """
        # PDF日期格式: D:YYYYMMDDHHmmSS
        match = re.match(r'D:(\d{4})(\d{2})(\d{2})', date_str)
        if match:
            year = match.group(1)
            month = match.group(2)
            day = match.group(3)
            return f"{year}-{month}-{day}"

        return None


# 创建全局实例
date_extractor_tool = DateExtractorTool()
