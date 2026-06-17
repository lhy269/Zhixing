from pathlib import Path

from docx import Document

from backend.app.tools.document.document_to_markdown import document_to_markdown_tool


def test_docx_to_markdown_preserves_headings_and_paragraphs(tmp_path: Path):
    path = tmp_path / "sample.docx"
    doc = Document()
    doc.add_heading("阶段进展", level=1)
    doc.add_paragraph("本阶段完成了文献调研。")
    doc.add_heading("关键结论", level=2)
    doc.add_paragraph("开放集识别方法需要结合 DAS 数据重新评估。")
    doc.save(path)

    result = document_to_markdown_tool.execute(str(path))

    assert result.success is True
    assert "# 阶段进展" in result.data["markdown"]
    assert "本阶段完成了文献调研。" in result.data["markdown"]
    assert "## 关键结论" in result.data["markdown"]
    assert "开放集识别方法需要结合 DAS 数据重新评估。" in result.data["markdown"]


def test_markdown_file_is_read_directly(tmp_path: Path):
    path = tmp_path / "sample.md"
    path.write_text("# 标题\n\n正文内容", encoding="utf-8")

    result = document_to_markdown_tool.execute(str(path))

    assert result.success is True
    assert result.data["markdown"] == "# 标题\n\n正文内容"


def test_txt_file_is_read_directly(tmp_path: Path):
    path = tmp_path / "sample.txt"
    path.write_text("普通文本内容", encoding="utf-8")

    result = document_to_markdown_tool.execute(str(path))

    assert result.success is True
    assert result.data["markdown"] == "普通文本内容"
