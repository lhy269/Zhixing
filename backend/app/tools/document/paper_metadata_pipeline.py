"""
Paper Metadata Pipeline

论文元数据提取流水线。
"""

from typing import Dict, Any
from ..base import BaseTool, ToolResult
from .pdf_text_extractor import pdf_text_extractor_tool
from .first_page_section_parser import first_page_section_parser_tool
from .field_extractors.title_extractor import title_extractor_tool
from .field_extractors.authors_extractor import authors_extractor_tool
from .field_extractors.abstract_extractor import abstract_extractor_tool
from .field_extractors.date_extractor import date_extractor_tool
from .field_extractors.source_extractor import source_extractor_tool
from .field_extractors.citation_extractor import citation_extractor_tool
from .field_extractors.tags_extractor import tags_extractor_tool
from ..paper_search.external_metadata_resolver import external_metadata_resolver_tool
from .metadata_merge_tool import metadata_merge_tool
from .validation_tool import validation_tool


class PaperMetadataPipelineTool(BaseTool):
    """论文元数据提取流水线"""

    name = "paper_metadata_pipeline"
    description = "论文元数据提取流水线，从PDF中提取完整元数据"
    parameters = {
        "type": "object",
        "properties": {
            "pdf_path": {
                "type": "string",
                "description": "PDF文件路径"
            }
        },
        "required": ["pdf_path"]
    }

    def execute(self, pdf_path: str) -> ToolResult:
        """
        执行论文元数据提取流水线

        Args:
            pdf_path: PDF文件路径

        Returns:
            ToolResult: 提取结果
        """
        try:
            tool_called = []
            tool_results = []

            # Step 1: PDF文本提取
            text_result = pdf_text_extractor_tool.run(pdf_path=pdf_path)
            tool_called.append("pdf_text_extractor")
            tool_results.append(text_result.model_dump())

            if not text_result.success:
                return ToolResult(
                    success=False,
                    error=f"PDF text extraction failed: {text_result.error}",
                    tool_name=self.name,
                )

            text_data = text_result.data
            first_page_text = text_data.get("first_page_text", "")
            pdf_metadata = text_data.get("metadata", {})

            # Step 2: 首页区域切分
            section_result = first_page_section_parser_tool.run(
                first_page_text=first_page_text,
                pdf_metadata=pdf_metadata,
            )
            tool_called.append("first_page_section_parser")
            tool_results.append(section_result.model_dump())

            sections = section_result.data if section_result.success else {}

            # Step 3: 提取各个字段
            # 3.1 标题
            title_result = title_extractor_tool.run(
                sections=sections,
                pdf_metadata=pdf_metadata,
            )
            tool_called.append("title_extractor")
            tool_results.append(title_result.model_dump())

            # 3.2 作者
            authors_result = authors_extractor_tool.run(sections=sections)
            tool_called.append("authors_extractor")
            tool_results.append(authors_result.model_dump())

            # 3.3 摘要
            abstract_result = abstract_extractor_tool.run(sections=sections)
            tool_called.append("abstract_extractor")
            tool_results.append(abstract_result.model_dump())

            # 3.4 日期
            date_result = date_extractor_tool.run(
                sections=sections,
                pdf_metadata=pdf_metadata,
            )
            tool_called.append("date_extractor")
            tool_results.append(date_result.model_dump())

            # 3.5 来源
            source_result = source_extractor_tool.run(
                sections=sections,
                pdf_metadata=pdf_metadata,
            )
            tool_called.append("source_extractor")
            tool_results.append(source_result.model_dump())

            # Step 4: DOI提取
            from .doi_regex_extractor import doi_regex_extractor_tool
            doi_result = doi_regex_extractor_tool.run(text=first_page_text)
            tool_called.append("doi_regex_extractor")
            tool_results.append(doi_result.model_dump())

            doi_value = doi_result.data.get("doi", {}).get("value", "") if doi_result.success else ""
            title_value = title_result.data.get("value", "") if title_result.success else ""

            # Step 5: 外部元数据解析
            external_result = external_metadata_resolver_tool.run(
                doi=doi_value,
                title=title_value,
            )
            tool_called.append("external_metadata_resolver")
            tool_results.append(external_result.model_dump())

            external_metadata = external_result.data if external_result.success else {}

            # Step 6: 引用数量提取
            citation_result = citation_extractor_tool.run(external_metadata=external_metadata)
            tool_called.append("citation_extractor")
            tool_results.append(citation_result.model_dump())

            # Step 6.5: 标签提取
            title_value = title_result.data.get("value", "") if title_result.success else ""
            abstract_value = abstract_result.data.get("value", "") if abstract_result.success else ""
            tags_result = tags_extractor_tool.run(
                sections=sections,
                title=title_value,
                abstract=abstract_value,
            )
            tool_called.append("tags_extractor")
            tool_results.append(tags_result.model_dump())

            # Step 7: 元数据合并
            # 将 date_extractor 结果转换为标准格式
            date_data = date_result.data if date_result.success else {}
            published_date_for_merge = {
                "value": date_data.get("selected_published_date") or date_data.get("published_date"),
                "date_type": date_data.get("published_date_type"),
                "evidence": date_data.get("evidence", ""),
                "confidence": date_data.get("confidence", 0.0),
            }

            # 将 citation_extractor 结果转换为标准格式
            citation_data = citation_result.data if citation_result.success else {}
            citation_for_merge = {
                "value": citation_data.get("value"),
                "citation_provider": citation_data.get("citation_provider"),
                "evidence": citation_data.get("evidence", ""),
                "confidence": citation_data.get("confidence", 0.0),
            }

            merge_result = metadata_merge_tool.run(
                metadata_sources=[
                    {
                        "title": title_result.data if title_result.success else {},
                        "authors": authors_result.data if authors_result.success else {},
                        "abstract": abstract_result.data if abstract_result.success else {},
                        "published_date": published_date_for_merge,
                        "source": source_result.data if source_result.success else {},
                        "citation_count": citation_for_merge,
                    },
                    doi_result.data if doi_result.success else {},
                    external_metadata.get("metadata", {}),
                ]
            )
            tool_called.append("metadata_merge_tool")
            tool_results.append(merge_result.model_dump())

            merged_metadata = merge_result.data if merge_result.success else {}

            # Step 8: 验证
            validation_result = validation_tool.run(metadata=merged_metadata)
            tool_called.append("validation_tool")
            tool_results.append(validation_result.model_dump())

            validation_data = validation_result.data if validation_result.success else {}
            validated_metadata = validation_data.get("validated_metadata", merged_metadata)

            # 构建最终结果（从 validated_metadata 构造）
            final_metadata = self._build_final_metadata(
                validated_metadata=validated_metadata,
                validation_data=validation_data,
                tool_called=tool_called,
                tool_results=tool_results,
                tags_result=tags_result,
            )

            return ToolResult(
                success=True,
                data=final_metadata,
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _build_final_metadata(
        self,
        validated_metadata: Dict[str, Any],
        validation_data: Dict[str, Any],
        tool_called: list,
        tool_results: list,
        tags_result: Any,
    ) -> Dict[str, Any]:
        """
        构建最终元数据（从 validated_metadata 构造）

        Args:
            validated_metadata: 验证后的元数据
            validation_data: 验证数据
            tool_called: 调用的工具列表
            tool_results: 工具结果列表
            tags_result: 标签提取结果

        Returns:
            Dict: 最终元数据
        """
        # 从 validated_metadata 提取字段
        title = validated_metadata.get("title", {})
        authors = validated_metadata.get("authors", {})
        doi = validated_metadata.get("doi", {})
        published_date = validated_metadata.get("published_date", {})
        source = validated_metadata.get("source", {})
        abstract = validated_metadata.get("abstract", {})
        citation_count = validated_metadata.get("citation_count", {})

        # 提取值
        title_value = title.get("value", "") if isinstance(title, dict) else title
        authors_value = authors.get("value", []) if isinstance(authors, dict) else authors
        doi_value = doi.get("value", "") if isinstance(doi, dict) else doi

        # 处理 published_date（支持新格式）
        if isinstance(published_date, dict):
            # 新格式：包含 date_candidates、selected_published_date 等
            published_date_value = published_date.get("selected_published_date") or published_date.get("value")
            published_date_type = published_date.get("published_date_type") or published_date.get("date_type")
        else:
            published_date_value = published_date
            published_date_type = None

        source_value = source.get("value", "") if isinstance(source, dict) else source
        source_type = source.get("source_type") if isinstance(source, dict) else None
        abstract_value = abstract.get("value", "") if isinstance(abstract, dict) else abstract

        # DOI 非空时自动生成 url
        url = None
        if doi_value:
            url = f"https://doi.org/{doi_value}"

        # citation_count 默认值为 null
        citation_value = None
        citation_provider = None
        if isinstance(citation_count, dict):
            citation_value = citation_count.get("value")
            citation_provider = citation_count.get("citation_provider")
        elif citation_count is not None:
            citation_value = citation_count

        # 只有外部 citation provider 成功返回时才写数字
        if citation_value is not None and not citation_provider:
            citation_value = None

        # 获取 tags
        tags = tags_result.data.get("value", []) if tags_result.success else []

        # 构建最终结果
        final_metadata = {
            "title": title_value,
            "authors": authors_value,
            "doi": doi_value,
            "url": url,
            "published_date": published_date_value,
            "published_date_type": published_date_type,
            "source": source_value,
            "source_type": source_type,
            "abstract": abstract_value,
            "tags": tags,
            "citation_count": citation_value,
            "citation_provider": citation_provider,
            "is_valid": validation_data.get("is_valid", False),
            "validation_errors": validation_data.get("errors", []),
            "validation_warnings": validation_data.get("warnings", []),
            "tool_called": tool_called,
            "tool_results": tool_results,
        }

        return final_metadata


# 创建全局实例
paper_metadata_pipeline_tool = PaperMetadataPipelineTool()
