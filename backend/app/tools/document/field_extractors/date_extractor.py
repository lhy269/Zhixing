"""
Date Extractor

从首页区块中提取发布日期。
"""

import re
from typing import Dict, Any, List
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

    # 期刊类型优先级
    PRIORITY_MAP = {
        "ieee": ["date_of_publication", "issue_date", "current_version_date", "accepted_date"],
        "elsevier": ["available_online", "issue_date", "accepted_date"],
        "optics": ["published", "issue_date"],
        "default": ["available_online", "date_of_publication", "published_online", "issue_date", "accepted_date"],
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
            date_candidates = {}

            # 1. 从 article_info_block 提取
            article_info_block = sections.get("article_info_block", {})
            info_text = article_info_block.get("text", "")
            if info_text:
                self._extract_from_article_info(info_text, date_candidates)

            # 2. 从 footer_metadata_block 提取
            footer_block = sections.get("footer_metadata_block", {})
            footer_text = footer_block.get("text", "")
            if footer_text:
                self._extract_from_footer(footer_text, date_candidates)

            # 3. 从 journal_header 提取
            journal_header = sections.get("journal_header", {})
            journal_text = journal_header.get("text", "")
            if journal_text:
                self._extract_from_journal_header(journal_text, date_candidates)

            # 4. 从 PDF metadata 提取
            if pdf_metadata:
                creation_date = pdf_metadata.get("creation_date", "")
                if creation_date:
                    parsed_date = self._parse_pdf_date(creation_date)
                    if parsed_date:
                        date_candidates["creation_date"] = {
                            "value": parsed_date,
                            "date_type": "creation_date",
                            "evidence": "pdf_metadata",
                            "confidence": 0.6,
                        }

            # 检测期刊类型
            journal_type = self._detect_journal_type(sections)

            # 根据期刊类型选择优先级
            selected = self._select_by_priority(date_candidates, journal_type)

            # 构建返回结果
            result_data = {
                "date_candidates": date_candidates,
                "selected_published_date": selected.get("value") if selected else None,
                "published_date": selected.get("value") if selected else None,
                "published_date_type": selected.get("date_type") if selected else None,
                "evidence": selected.get("evidence", "") if selected else "",
                "confidence": selected.get("confidence", 0.0) if selected else 0.0,
            }

            return ToolResult(
                success=True,
                data=result_data,
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _detect_journal_type(self, sections: Dict[str, Any]) -> str:
        """
        检测期刊类型

        Args:
            sections: 首页区块

        Returns:
            str: 期刊类型
        """
        publisher_header = sections.get("publisher_header", {})
        publisher = publisher_header.get("publisher", "").lower()

        journal_header = sections.get("journal_header", {})
        journal_text = journal_header.get("text", "").lower()

        # IEEE
        if "ieee" in publisher or "ieee" in journal_text:
            return "ieee"

        # Elsevier
        if "elsevier" in publisher or "sciencedirect" in publisher:
            return "elsevier"

        # Optics/Optica
        if "optics" in journal_text or "optica" in journal_text:
            return "optics"

        return "default"

    def _select_by_priority(self, date_candidates: Dict[str, Any], journal_type: str) -> Dict[str, Any]:
        """
        根据期刊类型选择优先级

        Args:
            date_candidates: 日期候选列表
            journal_type: 期刊类型

        Returns:
            Dict: 选择的日期
        """
        priority = self.PRIORITY_MAP.get(journal_type, self.PRIORITY_MAP["default"])

        for date_type in priority:
            if date_type in date_candidates:
                return date_candidates[date_type]

        # 如果没有匹配的，返回置信度最高的
        if date_candidates:
            return max(date_candidates.values(), key=lambda x: x.get("confidence", 0))

        return None

    def _extract_from_article_info(self, text: str, date_candidates: Dict[str, Any]):
        """
        从文章信息中提取日期

        Args:
            text: 文章信息文本
            date_candidates: 日期候选列表
        """
        # 匹配 "Available online X Month Year"
        match = re.search(r'Available\s+online\s+(\d+)\s+(\w+)\s+(\d{4})', text, re.IGNORECASE)
        if match:
            day = match.group(1)
            month_str = match.group(2).lower()
            year = match.group(3)
            month = self.MONTHS.get(month_str, '01')
            date_candidates["available_online"] = {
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
            date_candidates["date_of_publication"] = {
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
            date_candidates["published_online"] = {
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
            date_candidates["accepted_date"] = {
                "value": f"{year}-{month}-{day.zfill(2)}",
                "date_type": "accepted_date",
                "evidence": text,
                "confidence": 0.7,
            }

        # 匹配 "Received X Month Year"
        match = re.search(r'Received\s+(\d+)\s+(\w+)\s+(\d{4})', text, re.IGNORECASE)
        if match:
            day = match.group(1)
            month_str = match.group(2).lower()
            year = match.group(3)
            month = self.MONTHS.get(month_str, '01')
            date_candidates["received_date"] = {
                "value": f"{year}-{month}-{day.zfill(2)}",
                "date_type": "received_date",
                "evidence": text,
                "confidence": 0.6,
            }

        # 匹配 "Revised X Month Year"
        match = re.search(r'Revised\s+(\d+)\s+(\w+)\s+(\d{4})', text, re.IGNORECASE)
        if match:
            day = match.group(1)
            month_str = match.group(2).lower()
            year = match.group(3)
            month = self.MONTHS.get(month_str, '01')
            date_candidates["revised_date"] = {
                "value": f"{year}-{month}-{day.zfill(2)}",
                "date_type": "revised_date",
                "evidence": text,
                "confidence": 0.6,
            }

    def _extract_from_footer(self, text: str, date_candidates: Dict[str, Any]):
        """
        从页脚中提取日期

        Args:
            text: 页脚文本
            date_candidates: 日期候选列表
        """
        # 匹配 "Month Year" 格式
        match = re.search(r'(\w+)\s+(\d{4})', text)
        if match:
            month_str = match.group(1).lower()
            year = match.group(2)
            if month_str in self.MONTHS:
                month = self.MONTHS[month_str]
                date_candidates["issue_date"] = {
                    "value": f"{year}-{month}",
                    "date_type": "issue_date",
                    "evidence": text,
                    "confidence": 0.8,
                }

    def _extract_from_journal_header(self, text: str, date_candidates: Dict[str, Any]):
        """
        从期刊头部提取日期

        Args:
            text: 期刊头部文本
            date_candidates: 日期候选列表
        """
        # 匹配 "15 SEPTEMBER 2025" 格式
        match = re.search(r'(\d{1,2})\s+(\w+)\s+(\d{4})', text)
        if match:
            day = match.group(1)
            month_str = match.group(2).lower()
            year = match.group(3)
            if month_str in self.MONTHS:
                month = self.MONTHS[month_str]
                date_candidates["issue_date"] = {
                    "value": f"{year}-{month}-{day.zfill(2)}",
                    "date_type": "issue_date",
                    "evidence": text,
                    "confidence": 0.8,
                }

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
