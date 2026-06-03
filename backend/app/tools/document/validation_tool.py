"""
Validation Tool

验证元数据完整性，包括语义检查。
"""

import re
from typing import Dict, Any, List
from ..base import BaseTool, ToolResult


class ValidationTool(BaseTool):
    """元数据验证工具"""

    name = "validation_tool"
    description = "验证元数据完整性，包括语义检查"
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
            errors.extend(title_result.get("errors", []))
            warnings.extend(title_result.get("warnings", []))

            # 验证作者
            authors_result = self._validate_authors(metadata.get("authors"))
            errors.extend(authors_result.get("errors", []))
            warnings.extend(authors_result.get("warnings", []))

            # 验证DOI
            doi_result = self._validate_doi(metadata.get("doi"))
            errors.extend(doi_result.get("errors", []))
            warnings.extend(doi_result.get("warnings", []))

            # 验证发布日期
            date_result = self._validate_date(metadata.get("published_date"))
            errors.extend(date_result.get("errors", []))
            warnings.extend(date_result.get("warnings", []))

            # 验证来源
            source_result = self._validate_source(metadata.get("source"))
            errors.extend(source_result.get("errors", []))
            warnings.extend(source_result.get("warnings", []))

            # 验证摘要
            abstract_result = self._validate_abstract(metadata.get("abstract"))
            errors.extend(abstract_result.get("errors", []))
            warnings.extend(abstract_result.get("warnings", []))

            # 验证引用数量
            citation_result = self._validate_citation_count(metadata.get("citation_count"))
            errors.extend(citation_result.get("errors", []))
            warnings.extend(citation_result.get("warnings", []))

            # 语义检查
            semantic_result = self._semantic_checks(metadata)
            errors.extend(semantic_result.get("errors", []))
            warnings.extend(semantic_result.get("warnings", []))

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
        errors = []
        warnings = []

        if not title:
            errors.append("Title is required")
            return {"errors": errors, "warnings": warnings}

        if isinstance(title, dict):
            title = title.get("value", "")

        if not isinstance(title, str):
            errors.append("Title must be a string")
            return {"errors": errors, "warnings": warnings}

        if len(title) < 5:
            errors.append("Title is too short")

        if len(title) > 500:
            errors.append("Title is too long")

        return {"errors": errors, "warnings": warnings}

    def _validate_authors(self, authors: Any) -> Dict[str, Any]:
        """
        验证作者

        Args:
            authors: 作者

        Returns:
            Dict: 验证结果
        """
        errors = []
        warnings = []

        if not authors:
            warnings.append("Authors is empty")
            return {"errors": errors, "warnings": warnings}

        if isinstance(authors, dict):
            authors = authors.get("value", [])

        if not isinstance(authors, list):
            errors.append("Authors must be a list")
            return {"errors": errors, "warnings": warnings}

        for author in authors:
            if not isinstance(author, str):
                errors.append("Each author must be a string")

        return {"errors": errors, "warnings": warnings}

    def _validate_doi(self, doi: Any) -> Dict[str, Any]:
        """
        验证DOI

        Args:
            doi: DOI

        Returns:
            Dict: 验证结果
        """
        errors = []
        warnings = []

        if not doi:
            return {"errors": errors, "warnings": warnings}

        if isinstance(doi, dict):
            doi = doi.get("value", "")

        if not isinstance(doi, str):
            errors.append("DOI must be a string")
            return {"errors": errors, "warnings": warnings}

        # 验证DOI格式
        if not re.match(r'^10\.\d{4,}/', doi):
            errors.append("Invalid DOI format")

        return {"errors": errors, "warnings": warnings}

    def _validate_date(self, date: Any) -> Dict[str, Any]:
        """
        验证发布日期

        Args:
            date: 发布日期

        Returns:
            Dict: 验证结果
        """
        errors = []
        warnings = []

        if not date:
            return {"errors": errors, "warnings": warnings}

        if isinstance(date, dict):
            date = date.get("value", "")

        if not isinstance(date, str):
            errors.append("Date must be a string")
            return {"errors": errors, "warnings": warnings}

        # 验证日期格式
        date_patterns = [
            r'^\d{4}$',  # 年份
            r'^\d{4}-\d{2}$',  # 年-月
            r'^\d{4}-\d{2}-\d{2}$',  # 年-月-日
        ]

        is_valid = any(re.match(pattern, date) for pattern in date_patterns)

        if not is_valid:
            errors.append("Invalid date format")

        return {"errors": errors, "warnings": warnings}

    def _validate_source(self, source: Any) -> Dict[str, Any]:
        """
        验证来源

        Args:
            source: 来源

        Returns:
            Dict: 验证结果
        """
        errors = []
        warnings = []

        if not source:
            return {"errors": errors, "warnings": warnings}

        if isinstance(source, dict):
            source = source.get("value", "")

        if not isinstance(source, str):
            errors.append("Source must be a string")
            return {"errors": errors, "warnings": warnings}

        # 检查是否为 local_pdf
        if source == "local_pdf":
            errors.append("Source cannot be 'local_pdf', should be journal/conference name")

        return {"errors": errors, "warnings": warnings}

    def _validate_abstract(self, abstract: Any) -> Dict[str, Any]:
        """
        验证摘要

        Args:
            abstract: 摘要

        Returns:
            Dict: 验证结果
        """
        errors = []
        warnings = []

        if not abstract:
            return {"errors": errors, "warnings": warnings}

        if isinstance(abstract, dict):
            abstract = abstract.get("value", "")

        if not isinstance(abstract, str):
            errors.append("Abstract must be a string")

        return {"errors": errors, "warnings": warnings}

    def _validate_citation_count(self, citation_count: Any) -> Dict[str, Any]:
        """
        验证引用数量

        Args:
            citation_count: 引用数量

        Returns:
            Dict: 验证结果
        """
        errors = []
        warnings = []

        if citation_count is None:
            return {"errors": errors, "warnings": warnings}

        if isinstance(citation_count, dict):
            citation_count = citation_count.get("value")

        if citation_count is None:
            return {"errors": errors, "warnings": warnings}

        if not isinstance(citation_count, int):
            errors.append("Citation count must be an integer")

        if citation_count < 0:
            errors.append("Citation count must be non-negative")

        return {"errors": errors, "warnings": warnings}

    def _semantic_checks(self, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        语义检查

        Args:
            metadata: 元数据

        Returns:
            Dict: 检查结果
        """
        errors = []
        warnings = []

        # 检查标题是否像页眉
        title = metadata.get("title", {})
        if isinstance(title, dict):
            title_value = title.get("value", "")
        else:
            title_value = title

        if title_value:
            # 检查是否全大写且很短（可能是页眉）
            if title_value.isupper() and len(title_value) < 30:
                warnings.append("Title looks like a header (all uppercase, short)")

            # 检查标题是否包含 ϕ -OTDR（应该规范化为 ϕ-OTDR）
            if "ϕ -OTDR" in title_value or "φ -OTDR" in title_value:
                warnings.append("Title contains 'ϕ -OTDR', should be 'ϕ-OTDR'")

        # 检查作者是否像人名
        authors = metadata.get("authors", {})
        if isinstance(authors, dict):
            authors_value = authors.get("value", [])
        else:
            authors_value = authors

        if authors_value:
            # 检查是否包含非人名内容
            non_name_keywords = ['university', 'institute', 'college', 'school', 'china']
            for author in authors_value:
                if isinstance(author, str):
                    author_lower = author.lower()
                    if any(keyword in author_lower for keyword in non_name_keywords):
                        warnings.append(f"Author '{author}' looks like affiliation, not name")

        # 检查摘要
        abstract = metadata.get("abstract", {})
        if isinstance(abstract, dict):
            abstract_value = abstract.get("value")
        else:
            abstract_value = abstract

        if abstract_value:
            # 检查摘要是否以 ... 结尾（可能截断）
            if abstract_value.endswith("...") or "..." in abstract_value[-20:]:
                warnings.append("Abstract appears truncated (ends with ...)")

            # 检查摘要是否包含未解析的 ligature
            if "ﬁ" in abstract_value or "ﬂ" in abstract_value:
                warnings.append("Abstract contains unresolved ligatures")

            # 检查摘要是否完整（应该以句号结尾）
            if not abstract_value.strip().endswith((".", "!", "?")):
                warnings.append("Abstract may be incomplete (no ending punctuation)")
        else:
            # 摘要为空
            warnings.append("Abstract is missing")

        # 检查来源是否为 local_pdf
        source = metadata.get("source", {})
        if isinstance(source, dict):
            source_value = source.get("value")
        else:
            source_value = source

        if source_value == "local_pdf":
            errors.append("Source is 'local_pdf', should be journal/conference name")

        # 检查DOI存在但URL为空
        doi = metadata.get("doi", {})
        if isinstance(doi, dict):
            doi_value = doi.get("value")
        else:
            doi_value = doi

        url = metadata.get("url")
        if doi_value and not url:
            warnings.append("DOI exists but URL is empty")

        # 检查引用数量是否为伪默认0
        citation_count = metadata.get("citation_count", {})
        if isinstance(citation_count, dict):
            citation_value = citation_count.get("value")
            citation_provider = citation_count.get("citation_provider")
        else:
            citation_value = citation_count
            citation_provider = None

        if citation_value == 0 and not citation_provider:
            warnings.append("citation_count=0 without provider is unreliable; use null")

        # 检查 published_date 是否为空
        published_date = metadata.get("published_date", {})
        if isinstance(published_date, dict):
            published_date_value = published_date.get("value")
        else:
            published_date_value = published_date

        if published_date_value is None:
            warnings.append("published_date missing")

        return {"errors": errors, "warnings": warnings}


# 创建全局实例
validation_tool = ValidationTool()
