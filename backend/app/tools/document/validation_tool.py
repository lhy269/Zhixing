"""
Validation Tool

验证元数据完整性。
"""

import re
from typing import Dict, Any, List
from ..base import BaseTool, ToolResult


class ValidationTool(BaseTool):
    """元数据验证工具"""

    name = "validation_tool"
    description = "验证元数据完整性，检查必填字段和格式"
    parameters = {
        "type": "object",
        "properties": {
            "metadata": {
                "type": "object",
                "description": "待验证的元数据"
            }
        },
        "required": ["metadata"]
    }

    def execute(self, metadata: Dict[str, Any]) -> ToolResult:
        """
        执行元数据验证

        Args:
            metadata: 待验证的元数据

        Returns:
            ToolResult: 验证结果
        """
        try:
            errors = []
            warnings = []

            # 验证标题
            title_result = self._validate_title(metadata.get("title"))
            if not title_result["valid"]:
                errors.append(title_result["error"])
            if title_result.get("warning"):
                warnings.append(title_result["warning"])

            # 验证作者
            authors_result = self._validate_authors(metadata.get("authors"))
            if not authors_result["valid"]:
                errors.append(authors_result["error"])
            if authors_result.get("warning"):
                warnings.append(authors_result["warning"])

            # 验证DOI
            doi_result = self._validate_doi(metadata.get("doi"))
            if not doi_result["valid"]:
                errors.append(doi_result["error"])

            # 验证发布日期
            date_result = self._validate_date(metadata.get("published_date"))
            if not date_result["valid"]:
                errors.append(date_result["error"])

            # 验证来源
            source_result = self._validate_source(metadata.get("source"))
            if not source_result["valid"]:
                errors.append(source_result["error"])

            # 验证摘要
            abstract_result = self._validate_abstract(metadata.get("abstract"))
            if not abstract_result["valid"]:
                errors.append(abstract_result["error"])

            # 验证引用数量
            citation_result = self._validate_citation_count(metadata.get("citation_count"))
            if not citation_result["valid"]:
                errors.append(citation_result["error"])

            is_valid = len(errors) == 0

            return ToolResult(
                success=True,
                data={
                    "is_valid": is_valid,
                    "errors": errors,
                    "warnings": warnings,
                    "validated_metadata": metadata,
                },
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _validate_title(self, title: Any) -> Dict[str, Any]:
        """
        验证标题

        Args:
            title: 标题

        Returns:
            Dict: 验证结果
        """
        if not title:
            return {"valid": False, "error": "Title is required"}

        if isinstance(title, dict):
            title = title.get("value", "")

        if not isinstance(title, str):
            return {"valid": False, "error": "Title must be a string"}

        if len(title) < 5:
            return {"valid": False, "error": "Title is too short"}

        if len(title) > 500:
            return {"valid": False, "error": "Title is too long"}

        return {"valid": True}

    def _validate_authors(self, authors: Any) -> Dict[str, Any]:
        """
        验证作者

        Args:
            authors: 作者

        Returns:
            Dict: 验证结果
        """
        if not authors:
            return {"valid": True, "warning": "Authors is empty"}

        if isinstance(authors, dict):
            authors = authors.get("value", [])

        if not isinstance(authors, list):
            return {"valid": False, "error": "Authors must be a list"}

        for author in authors:
            if not isinstance(author, str):
                return {"valid": False, "error": "Each author must be a string"}

        return {"valid": True}

    def _validate_doi(self, doi: Any) -> Dict[str, Any]:
        """
        验证DOI

        Args:
            doi: DOI

        Returns:
            Dict: 验证结果
        """
        if not doi:
            return {"valid": True}  # DOI是可选的

        if isinstance(doi, dict):
            doi = doi.get("value", "")

        if not isinstance(doi, str):
            return {"valid": False, "error": "DOI must be a string"}

        # 验证DOI格式
        if not re.match(r'^10\.\d{4,}/', doi):
            return {"valid": False, "error": "Invalid DOI format"}

        return {"valid": True}

    def _validate_date(self, date: Any) -> Dict[str, Any]:
        """
        验证发布日期

        Args:
            date: 发布日期

        Returns:
            Dict: 验证结果
        """
        if not date:
            return {"valid": True}  # 日期是可选的

        if isinstance(date, dict):
            date = date.get("value", "")

        if not isinstance(date, str):
            return {"valid": False, "error": "Date must be a string"}

        # 验证日期格式
        date_patterns = [
            r'^\d{4}$',  # 年份
            r'^\d{4}-\d{2}$',  # 年-月
            r'^\d{4}-\d{2}-\d{2}$',  # 年-月-日
        ]

        is_valid = any(re.match(pattern, date) for pattern in date_patterns)

        if not is_valid:
            return {"valid": False, "error": "Invalid date format"}

        return {"valid": True}

    def _validate_source(self, source: Any) -> Dict[str, Any]:
        """
        验证来源

        Args:
            source: 来源

        Returns:
            Dict: 验证结果
        """
        if not source:
            return {"valid": True}  # 来源是可选的

        if isinstance(source, dict):
            source = source.get("value", "")

        if not isinstance(source, str):
            return {"valid": False, "error": "Source must be a string"}

        return {"valid": True}

    def _validate_abstract(self, abstract: Any) -> Dict[str, Any]:
        """
        验证摘要

        Args:
            abstract: 摘要

        Returns:
            Dict: 验证结果
        """
        if not abstract:
            return {"valid": True}  # 摘要是可选的

        if isinstance(abstract, dict):
            abstract = abstract.get("value", "")

        if not isinstance(abstract, str):
            return {"valid": False, "error": "Abstract must be a string"}

        return {"valid": True}

    def _validate_citation_count(self, citation_count: Any) -> Dict[str, Any]:
        """
        验证引用数量

        Args:
            citation_count: 引用数量

        Returns:
            Dict: 验证结果
        """
        if citation_count is None:
            return {"valid": True}  # 引用数量是可选的

        if isinstance(citation_count, dict):
            citation_count = citation_count.get("value")

        if citation_count is None:
            return {"valid": True}

        if not isinstance(citation_count, int):
            return {"valid": False, "error": "Citation count must be an integer"}

        if citation_count < 0:
            return {"valid": False, "error": "Citation count must be non-negative"}

        return {"valid": True}


# 创建全局实例
validation_tool = ValidationTool()
