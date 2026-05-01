"""
Paper Metadata Pipeline

论文元数据提取流水线。
"""

from typing import Dict, Any
from ..base import BaseTool, ToolResult
from .pdf_text_extractor import pdf_text_extractor_tool
from .first_page_metadata_extractor import first_page_metadata_extractor_tool
from .doi_regex_extractor import doi_regex_extractor_tool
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

            # Step 2: 首页元数据提取
            first_page_result = first_page_metadata_extractor_tool.run(
                first_page_text=first_page_text
            )
            tool_called.append("first_page_metadata_extractor")
            tool_results.append(first_page_result.model_dump())

            first_page_metadata = first_page_result.data if first_page_result.success else {}

            # Step 3: DOI正则提取
            doi_result = doi_regex_extractor_tool.run(text=first_page_text)
            tool_called.append("doi_regex_extractor")
            tool_results.append(doi_result.model_dump())

            doi_metadata = doi_result.data if doi_result.success else {}

            # Step 4: 外部元数据解析
            doi_value = doi_metadata.get("doi", {}).get("value", "")
            title_value = first_page_metadata.get("title", {}).get("value", "")

            external_result = external_metadata_resolver_tool.run(
                doi=doi_value,
                title=title_value
            )
            tool_called.append("external_metadata_resolver")
            tool_results.append(external_result.model_dump())

            external_metadata = external_result.data if external_result.success else {}

            # Step 5: 元数据合并
            merge_result = metadata_merge_tool.run(
                metadata_sources=[
                    first_page_metadata,
                    doi_metadata,
                    external_metadata,
                ]
            )
            tool_called.append("metadata_merge_tool")
            tool_results.append(merge_result.model_dump())

            merged_metadata = merge_result.data if merge_result.success else {}

            # Step 6: 验证
            validation_result = validation_tool.run(metadata=merged_metadata)
            tool_called.append("validation_tool")
            tool_results.append(validation_result.model_dump())

            validation_data = validation_result.data if validation_result.success else {}

            # 构建最终结果
            final_metadata = {
                "title": merged_metadata.get("title", {}).get("value", ""),
                "authors": merged_metadata.get("authors", {}).get("value", []),
                "doi": merged_metadata.get("doi", {}).get("value", ""),
                "published_date": merged_metadata.get("published_date", {}).get("value"),
                "source": merged_metadata.get("source", {}).get("value", ""),
                "abstract": merged_metadata.get("abstract", {}).get("value", ""),
                "citation_count": merged_metadata.get("citation_count", {}).get("value"),
                "is_valid": validation_data.get("is_valid", False),
                "validation_errors": validation_data.get("errors", []),
                "validation_warnings": validation_data.get("warnings", []),
                "tool_called": tool_called,
                "tool_results": tool_results,
            }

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


# 创建全局实例
paper_metadata_pipeline_tool = PaperMetadataPipelineTool()
