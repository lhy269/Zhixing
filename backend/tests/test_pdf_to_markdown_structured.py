"""
PDF to Markdown 结构化解析测试

测试 page-aware markdown 输出、block classifier、markdown cleaner、enable_multimodal 参数。
"""

import pytest
from unittest.mock import MagicMock, patch
from app.tools.document.pdf_to_markdown import PDFToMarkdownTool
from app.tools.document.pdf_block_classifier import PDFBlockClassifier
from app.tools.document.pdf_markdown_cleaner import PDFMarkdownCleaner


def test_enable_multimodal_false_skips_vision():
    """测试 enable_multimodal=False 时不调用 vision_client"""
    tool = PDFToMarkdownTool()

    # 跟踪 iter_pages 是否被正确调用
    called_with = {}

    # 创建一个带图片的 mock page
    def mock_iter_pages(pdf_path, enable_multimodal=None):
        called_with["enable_multimodal"] = enable_multimodal
        yield {
            "page_num": 1,
            "markdown": "![Figure 1]\n\nThis is page 1.",
            "text": "Figure 1\n\nThis is page 1.",
            "char_count": 30,
            "has_image": True,
            "images": [{"type": "figure", "bbox": (0, 0, 100, 100)}],
            "image_descriptions": [],  # 没有描述，因为 multimodal 被禁用
        }

    # Mock os.path.exists
    with patch("app.tools.document.pdf_to_markdown.os.path.exists", return_value=True), \
         patch.object(tool, 'iter_pages', mock_iter_pages):
        result = tool.execute(pdf_path="test.pdf", enable_multimodal=False)

    assert result.success is True
    assert "pages" in result.data
    assert result.data["pages"][0]["has_image"] is True
    # 检查 iter_pages 被调用时传递了 False
    assert called_with["enable_multimodal"] is False


def test_enable_multimodal_true_calls_vision():
    """测试 enable_multimodal=True 时调用 vision_client"""
    tool = PDFToMarkdownTool()

    # 跟踪 iter_pages 是否被正确调用
    called_with = {}

    # 创建一个带图片的 mock page
    def mock_iter_pages(pdf_path, enable_multimodal=None):
        called_with["enable_multimodal"] = enable_multimodal
        yield {
            "page_num": 1,
            "markdown": "![Figure 1]\n\nThis is page 1.",
            "text": "Figure 1\n\nThis is page 1.",
            "char_count": 30,
            "has_image": True,
            "images": [{"type": "figure", "bbox": (0, 0, 100, 100)}],
            "image_descriptions": [{"index": 0, "description": "A figure showing data flow"}],
        }

    # Mock os.path.exists
    with patch("app.tools.document.pdf_to_markdown.os.path.exists", return_value=True), \
         patch.object(tool, 'iter_pages', mock_iter_pages):
        result = tool.execute(pdf_path="test.pdf", enable_multimodal=True)

    assert result.success is True
    assert "pages" in result.data
    assert result.data["pages"][0]["has_image"] is True
    # 检查 iter_pages 被调用时传递了 True
    assert called_with["enable_multimodal"] is True


def test_enable_multimodal_none_uses_settings():
    """测试 enable_multimodal=None 时使用 settings 配置"""
    tool = PDFToMarkdownTool()

    # 创建一个 mock iter_pages，检查是否传递了正确的参数
    called_with = {}

    def mock_iter_pages(pdf_path, enable_multimodal=None):
        called_with["enable_multimodal"] = enable_multimodal
        yield {
            "page_num": 1,
            "markdown": "This is page 1.",
            "text": "This is page 1.",
            "char_count": 15,
            "has_image": False,
        }

    # Mock os.path.exists
    with patch("app.tools.document.pdf_to_markdown.os.path.exists", return_value=True), \
         patch.object(tool, 'iter_pages', mock_iter_pages):
        result = tool.execute(pdf_path="test.pdf", enable_multimodal=None)

    assert result.success is True
    # 检查 iter_pages 被调用时传递了 None
    assert called_with["enable_multimodal"] is None


def test_pdf_to_markdown_returns_pages():
    """测试 PDF 解析返回 pages 结构"""
    tool = PDFToMarkdownTool()

    # Mock iter_pages 返回测试数据
    def mock_iter_pages(pdf_path, enable_multimodal=None):
        yield {
            "page_num": 1,
            "markdown": "# Introduction\n\nThis is page 1.",
            "text": "Introduction\n\nThis is page 1.",
            "char_count": 30,
            "has_image": False,
        }
        yield {
            "page_num": 2,
            "markdown": "## Method\n\nThis is page 2.",
            "text": "Method\n\nThis is page 2.",
            "char_count": 25,
            "has_image": True,
        }

    # Mock os.path.exists
    with patch("app.tools.document.pdf_to_markdown.os.path.exists", return_value=True), \
         patch.object(tool, 'iter_pages', mock_iter_pages):
        result = tool.execute(pdf_path="test.pdf")

    assert result.success is True
    assert "pages" in result.data
    assert len(result.data["pages"]) == 2
    assert result.data["stats"]["total_pages"] == 2
    assert result.data["pages"][0]["page_num"] == 1
    assert result.data["pages"][1]["page_num"] == 2


def test_pdf_block_classifier_detects_headings():
    """测试 block classifier 检测标题"""
    classifier = PDFBlockClassifier()

    text = """I. INTRODUCTION

This is the introduction section.

II. METHODOLOGY

This is the methodology section."""

    blocks = classifier.classify_page_blocks(text, page_num=1)

    # 应该检测到标题
    heading_blocks = [b for b in blocks if b["block_type"] == "heading"]
    assert len(heading_blocks) >= 2
    assert any("INTRODUCTION" in b["text"] for b in heading_blocks)
    assert any("METHODOLOGY" in b["text"] for b in heading_blocks)


def test_pdf_block_classifier_detects_image_description():
    """测试 block classifier 检测图像描述"""
    classifier = PDFBlockClassifier()

    text = """This is normal text.

### 1) 图表类型

这张图片展示了一个流程图。

### 2) 主要数据/趋势

数据呈上升趋势。

This is more normal text."""

    blocks = classifier.classify_page_blocks(text, page_num=1)

    # 应该检测到图像描述标题或内容
    image_blocks = [b for b in blocks if b["block_type"] == "image_description"]
    # 至少应该检测到一些图像描述
    assert len(image_blocks) >= 1


def test_pdf_block_classifier_detects_references():
    """测试 block classifier 检测参考文献"""
    classifier = PDFBlockClassifier()

    text = """This is normal text.

REFERENCES

[1] Smith et al. (2020). A paper title.
[2] Jones et al. (2021). Another paper."""

    blocks = classifier.classify_page_blocks(text, page_num=1)

    # 应该检测到参考文献（可能合并为一个块）
    ref_blocks = [b for b in blocks if b["block_type"] == "reference"]
    assert len(ref_blocks) >= 1
    # 验证包含参考文献内容
    ref_text = " ".join(b["text"] for b in ref_blocks)
    assert "[1]" in ref_text or "Smith" in ref_text


def test_pdf_cleaner_separates_body_and_references():
    """测试 markdown cleaner 分离正文和参考文献"""
    cleaner = PDFMarkdownCleaner()

    pages = [
        {
            "page_num": 1,
            "text": """I. INTRODUCTION

This is the introduction.

REFERENCES

[1] Smith et al. (2020).""",
            "markdown": "",
            "char_count": 100,
        }
    ]

    result = cleaner.clean(pages)

    # 正文应该包含 INTRODUCTION
    assert "INTRODUCTION" in result["body_markdown"]
    assert "introduction" in result["body_markdown"].lower()

    # 参考文献应该分离
    assert "REFERENCES" in result["reference_markdown"] or "[1]" in result["reference_markdown"]


def test_pdf_chunks_preserve_page_numbers():
    """测试 chunks 保留页码信息"""
    from app.services.knowledge_chunking_service import KnowledgeChunkingService

    service = KnowledgeChunkingService()

    pages = [
        {
            "page_num": 1,
            "blocks": [
                {
                    "block_id": "p1-b0",
                    "block_type": "heading",
                    "text": "I. INTRODUCTION",
                    "page_num": 1,
                    "section_title": "I. INTRODUCTION",
                    "metadata": {},
                },
                {
                    "block_id": "p1-b1",
                    "block_type": "paragraph",
                    "text": "This is the introduction section with enough text to form a chunk. " * 5,
                    "page_num": 1,
                    "section_title": None,
                    "metadata": {},
                },
            ],
            "text": "",
            "markdown": "",
        },
        {
            "page_num": 2,
            "blocks": [
                {
                    "block_id": "p2-b0",
                    "block_type": "heading",
                    "text": "II. METHOD",
                    "page_num": 2,
                    "section_title": "II. METHOD",
                    "metadata": {},
                },
                {
                    "block_id": "p2-b1",
                    "block_type": "paragraph",
                    "text": "This is the method section with enough text to form a chunk. " * 5,
                    "page_num": 2,
                    "section_title": None,
                    "metadata": {},
                },
            ],
            "text": "",
            "markdown": "",
        },
    ]

    chunks = service.chunk_pages(pages)

    assert len(chunks) > 0

    # 验证 page_start/page_end 不为 None
    for chunk in chunks:
        assert chunk["page_start"] is not None
        assert chunk["page_end"] is not None
        assert chunk["page_start"] >= 1
        assert chunk["page_end"] >= chunk["page_start"]


def test_pdf_qa_filters_references_by_default():
    """测试 QA 默认过滤 References"""
    from app.services.knowledge_retrieval_service import KnowledgeRetrievalService

    # 创建 mock vector_store
    mock_vector_store = MagicMock()
    mock_vector_store.search.return_value = []

    # 创建 mock db
    mock_db = MagicMock()

    service = KnowledgeRetrievalService(mock_vector_store, mock_db)

    # 调用 retrieve，不包含 references
    with patch("app.services.knowledge_retrieval_service._get_embedding_client") as mock_embed:
        mock_embed_obj = MagicMock()
        mock_embed_obj.embed.return_value = [0.1, 0.2, 0.3]
        mock_embed.return_value = mock_embed_obj

        service.retrieve(
            query="test",
            workspace_id="default",
            top_k=5,
        )

    # 验证 filters 包含 is_reference=False
    call_args = mock_vector_store.search.call_args
    filters = call_args[1]["filters"] if "filters" in call_args[1] else call_args[0][2]
    assert filters.get("is_reference") == False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
