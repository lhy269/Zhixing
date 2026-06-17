"""
Document to Markdown converter.

Converts writing samples into Markdown before style analysis. This keeps
template structure parsing separate from writing-style extraction.
"""

from pathlib import Path
from typing import List

from ..base import BaseTool, ToolResult
from .pdf_to_markdown import pdf_to_markdown_tool


class DocumentToMarkdownTool(BaseTool):
    """Convert supported document files to Markdown."""

    name = "document_to_markdown"
    description = "将 docx/pdf/md/txt 文档转换为 Markdown，用于写作风格分析"
    parameters = {
        "type": "object",
        "properties": {
            "file_path": {"type": "string", "description": "文档路径"},
        },
        "required": ["file_path"],
    }

    def execute(self, file_path: str) -> ToolResult:
        path = Path(file_path)
        if not path.exists():
            return ToolResult(success=False, error=f"File not found: {file_path}", tool_name=self.name)

        suffix = path.suffix.lower()
        try:
            if suffix == ".docx":
                markdown = self._docx_to_markdown(path)
            elif suffix in {".md", ".txt"}:
                markdown = path.read_text(encoding="utf-8")
            elif suffix == ".pdf":
                result = pdf_to_markdown_tool.execute(pdf_path=str(path))
                if not result.success:
                    return ToolResult(success=False, error=result.error, tool_name=self.name)
                markdown = result.data.get("markdown", "")
            else:
                return ToolResult(
                    success=False,
                    error="Unsupported file type. Supported: .docx, .pdf, .md, .txt",
                    tool_name=self.name,
                )

            return ToolResult(
                success=True,
                data={
                    "markdown": markdown,
                    "source_path": str(path),
                    "char_count": len(markdown),
                },
                tool_name=self.name,
            )
        except Exception as exc:
            return ToolResult(success=False, error=str(exc), tool_name=self.name)

    def _docx_to_markdown(self, path: Path) -> str:
        from docx import Document

        doc = Document(path)
        lines: List[str] = []
        for paragraph in doc.paragraphs:
            text = paragraph.text.strip()
            if not text:
                continue

            style_name = paragraph.style.name if paragraph.style else ""
            if style_name.startswith("Heading"):
                level = self._heading_level(style_name)
                lines.append(f"{'#' * level} {text}")
            elif style_name.startswith("List"):
                lines.append(f"- {text}")
            else:
                lines.append(text)

        return "\n\n".join(lines)

    def _heading_level(self, style_name: str) -> int:
        digits = "".join(ch for ch in style_name if ch.isdigit())
        if not digits:
            return 1
        return max(1, min(int(digits), 6))


document_to_markdown_tool = DocumentToMarkdownTool()
