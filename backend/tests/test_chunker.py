"""
PDF Chunker 测试

测试 pdf_chunker 工具的分块逻辑。
使用 mock 避免解析真实 PDF。
"""

import pytest
from unittest.mock import MagicMock, patch
from app.tools.document.pdf_chunker import PDFChunkerTool


def test_chunker_splits_markdown_text():
    """测试 Markdown 文本分块"""
    tool = PDFChunkerTool()

    # 创建一个足够长的 Markdown 文本
    markdown_text = """# 第一章 引言

这是引言的内容，介绍项目的背景和目标。本项目旨在构建一个面向知识研发流程的交互式 AI Agent 工作台。
通过集成多种工具和模型，帮助用户更高效地进行文献检索、论文分析、项目对齐等任务。
系统支持多种知识源类型，包括论文、会议纪要、项目文档等。

# 第二章 方法

这是方法的内容，描述具体的技术方案。我们采用了 RAG（检索增强生成）技术栈，
结合向量数据库和大语言模型，实现了基于证据的问答系统。
系统的核心组件包括：知识解析器、文本分块器、向量索引服务、检索服务等。

# 第三章 结果

这是结果的内容，展示实验数据和分析。实验结果表明，我们的系统在多个评测指标上都取得了显著的提升。
特别是在证据覆盖率和引用有效性方面，系统表现优异。
"""

    result = tool.execute(
        paper_id="test",
        markdown=markdown_text,
        chunk_size=500,
        overlap=50,
    )

    assert result.success is True
    assert result.data["total_chunks"] > 0

    chunks = result.data["chunks"]
    assert len(chunks) > 0

    # 验证 chunk 结构
    for chunk in chunks:
        assert "chunk_index" in chunk
        assert "text" in chunk
        assert "section_title" in chunk
        assert "token_count" in chunk
        assert len(chunk["text"]) > 0


def test_chunker_handles_short_text():
    """测试短文本分块"""
    tool = PDFChunkerTool()

    result = tool.execute(
        paper_id="test",
        markdown="这是一个短文本。",
        chunk_size=500,
        overlap=50,
    )

    assert result.success is True
    assert result.data["total_chunks"] == 1


def test_chunker_requires_input():
    """测试需要提供 pdf_path 或 markdown"""
    tool = PDFChunkerTool()

    result = tool.execute(paper_id="test")

    assert result.success is False
    assert "Either pdf_path or markdown must be provided" in result.error


def test_chunker_detects_section_titles():
    """测试章节标题检测"""
    tool = PDFChunkerTool()

    markdown_text = """# Abstract

This is the abstract of the paper.

# Introduction

This is the introduction section.

# Methodology

This is the methodology section.

# Results

This is the results section.
"""

    result = tool.execute(
        paper_id="test",
        markdown=markdown_text,
        chunk_size=200,
        overlap=50,
    )

    assert result.success is True

    chunks = result.data["chunks"]
    # 验证章节标题被正确识别
    section_titles = [c["section_title"] for c in chunks if c["section_title"]]
    assert len(section_titles) > 0


# ===== KnowledgeChunkingService 测试 =====

from app.services.knowledge_chunking_service import KnowledgeChunkingService


def make_pages():
    """构建模拟页面数据。"""
    return [
        {
            "page_num": 1,
            "blocks": [
                {"block_type": "heading", "text": "Introduction",
                 "section_title": "Introduction"},
                {"block_type": "paragraph",
                 "text": "Belt conveyors are critical components of coal mine transportation. "
                         "Distributed Acoustic Sensing (DAS) provides a novel approach for fault diagnosis. "
                         "This paper investigates intelligent fault diagnosis using DAS data."},
                {"block_type": "heading", "text": "Method",
                 "section_title": "Proposed Method"},
                {"block_type": "paragraph",
                 "text": "We propose MSAL-CNN, a multi-scale attention convolutional neural network. "
                         "The architecture combines multi-scale feature extraction with attention mechanisms."},
            ]
        },
        {
            "page_num": 2,
            "blocks": [
                {"block_type": "paragraph",
                 "text": "The DAS signal is segmented into fixed-length windows. Each window is "
                         "transformed into a grayscale image by normalizing the amplitude values to [0, 255]."},
                {"block_type": "table",
                 "text": "Table 1: Comparison of CNN, SVM, and MSAL-CNN on fault diagnosis accuracy."},
                {"block_type": "heading", "text": "Experiments",
                 "section_title": "Experimental Results"},
                {"block_type": "paragraph",
                 "text": "Experimental results demonstrate that MSAL-CNN achieves 98.93% accuracy, "
                         "outperforming SVM (92.1%) and standard CNN (94.5%) on the DAS fault dataset."},
            ]
        },
        {
            "page_num": 6,
            "blocks": [
                {"block_type": "reference",
                 "text": "[1] Smith et al., Fault Diagnosis in Belt Conveyors, IEEE Trans., 2020."},
                {"block_type": "reference",
                 "text": "[2] Zhang et al., Deep Learning for DAS Signal Processing, Neural Networks, 2021."},
                {"block_type": "heading", "text": "Conclusion",
                 "section_title": "Conclusion"},
                {"block_type": "paragraph",
                 "text": "This paper presented a novel grayscale image transformation framework "
                         "combining DAS data with MSAL-CNN for intelligent fault diagnosis."},
            ]
        },
    ]


class TestKnowledgeChunkingService:
    """KnowledgeChunkingService.chunk_pages 测试。"""

    def test_basic_chunking(self):
        pages = make_pages()
        svc = KnowledgeChunkingService()
        chunks = svc.chunk_pages(pages, chunk_size=2400, overlap=400)
        assert len(chunks) > 0
        # 验证结构
        for c in chunks:
            assert "chunk_index" in c
            assert "text" in c
            assert "page_start" in c
            assert "block_types" in c
            assert "is_reference" in c

    def test_section_title_inheritance(self):
        """Heading 前的文本不应获得新 heading 的 title。"""
        pages = make_pages()
        svc = KnowledgeChunkingService()
        chunks = svc.chunk_pages(pages, chunk_size=2400, overlap=400)

        # 找到 Introduction 段落 → 它的 section_title 应该是 "Introduction"
        intro_chunks = [c for c in chunks
                        if "belt conveyors" in c.get("text", "").lower()]
        if intro_chunks:
            assert intro_chunks[0].get("section_title") == "Introduction"

        # Method 后的段落 → section_title 应该是 "Proposed Method"
        method_chunks = [c for c in chunks
                         if "MSAL-CNN" in c.get("text", "")]
        if method_chunks:
            assert method_chunks[0].get("section_title") == "Proposed Method"

    def test_long_block_split(self):
        """单 block 超 chunk_size 时应被 _split_long_text 拆分。"""
        svc = KnowledgeChunkingService()
        long_text = "x" * 5000  # 远超 2400
        pages = [{
            "page_num": 1,
            "blocks": [{"block_type": "paragraph", "text": long_text}],
        }]
        chunks = svc.chunk_pages(pages, chunk_size=2400, overlap=400)
        # 应该被拆成多个 chunks
        assert len(chunks) >= 2, f"Expected >=2 chunks for 5000-char block, got {len(chunks)}"
        # 每个 chunk 不应超过 chunk_size 太多
        for c in chunks:
            assert len(c["text"]) <= 2400 + 200, \
                f"Chunk too long: {len(c['text'])} chars"

    def test_reference_chunk_marked(self):
        """Reference block 应标记 is_reference=True。"""
        pages = make_pages()
        svc = KnowledgeChunkingService()
        chunks = svc.chunk_pages(pages, chunk_size=2400, overlap=400)
        ref_chunks = [c for c in chunks if c.get("is_reference")]
        assert len(ref_chunks) > 0, "Expected at least 1 reference chunk"
        for rc in ref_chunks:
            assert rc["is_reference"] is True

    def test_table_chunk_marked(self):
        """Table block 应标记 is_table=True。"""
        pages = make_pages()
        svc = KnowledgeChunkingService()
        chunks = svc.chunk_pages(pages, chunk_size=2400, overlap=400)
        table_chunks = [c for c in chunks if c.get("is_table")]
        assert len(table_chunks) > 0, "Expected at least 1 table chunk"

    def test_page_start_end_preserved(self):
        """chunk 应保留正确的 page_start / page_end。"""
        pages = make_pages()
        svc = KnowledgeChunkingService()
        chunks = svc.chunk_pages(pages, chunk_size=2400, overlap=400)
        for c in chunks:
            assert c["page_start"] is not None
            assert c["page_start"] >= 1


# ===== 新增测试：中文标题切分 =====

CN_WEEKLY_REPORT = """周会报告（6月1日）

本周计划
理解前向传感论文，调研前向传输分布式传感系统的多点定位方法。重点阅读了相关文献，
分析了不同定位算法的优缺点，并与现有方案进行了对比。

执行情况
完成 PDEA 相位微分方法调研，分析了 AOM 100MHz 和 150MHz 频移方案。
对实验结果进行了对比分析，验证了相位差分的有效性。同时整理了实验数据和图表，
为后续报告撰写做准备。

问题与风险
双振动定位中存在频率混叠问题，需要进一步研究频率分离算法。
目前的实验环境也存在一些限制，信号噪声比不够理想。

下周计划
继续验证频率分离和互相关定位方法，准备实验数据。同时开始撰写阶段性汇报文档，
总结已完成的工作内容和关键技术点，为下周组会汇报做准备。
"""


class TestChineseHeadingChunking:
    """中文周报按标题切分。"""

    def test_chunks_by_headings(self):
        svc = KnowledgeChunkingService()
        chunks = svc.chunk(CN_WEEKLY_REPORT, source_type="project_doc")

        assert len(chunks) >= 3, f"Expected >=3 chunks, got {len(chunks)}"

        # 检查 section_title
        titles = {c.get("section_title") for c in chunks if c.get("section_title")}
        assert "本周计划" in titles, f"Missing 本周计划 in {titles}"
        assert "执行情况" in titles, f"Missing 执行情况 in {titles}"
        assert "问题与风险" in titles, f"Missing 问题与风险 in {titles}"
        assert "下周计划" in titles, f"Missing 下周计划 in {titles}"

        # 检查 chunk 大小不超过 profile chunk_size
        for c in chunks:
            assert len(c["text"]) > 0
            assert len(c["text"]) <= 1000, f"Chunk too long: {len(c['text'])} chars"

        # 检查 section_title 不污染其他 chunk
        for c in chunks:
            if c.get("section_title") in ("本周计划",):
                assert "执行情况" not in c["text"][:30]

    def test_chunks_not_empty(self):
        svc = KnowledgeChunkingService()
        chunks = svc.chunk(CN_WEEKLY_REPORT, source_type="project_doc")
        for c in chunks:
            assert c["text"].strip(), f"Empty chunk found: {c['chunk_index']}"

    def test_merged_headings_preserved(self):
        """短文本合并时 section 信息不能全部丢失。"""
        svc = KnowledgeChunkingService()
        short_text = """本周计划
理解前向传感论文。

执行情况
完成PDEA方法调研。

问题与风险
频率混叠问题。

下周计划
验证频率分离。"""
        chunks = svc.chunk(short_text, source_type="project_doc")
        # 收集所有 section_title 和 merged_headings
        all_titles = set()
        for c in chunks:
            if c.get("section_title"):
                all_titles.add(c["section_title"])
            for h in c.get("merged_headings", []):
                all_titles.add(h)
        # 至少保留 2 个以上的标题信息
        assert len(all_titles) >= 2, f"Expected >=2 heading info preserved, got {all_titles}"


class TestChineseLongParagraphSplit:
    """中文长段落按中文句号边界切。"""

    def test_splits_on_chinese_period(self):
        svc = KnowledgeChunkingService()
        # 构造超长中文段落（>2000 字，大量 。）
        long_text = "这是一段测试文本。" * 150  # ~1500 字
        long_text += "。".join(["第{}部分内容".format(i) for i in range(20)])  # 加更多
        # 确保 > 2000 字
        while len(long_text) < 2500:
            long_text += "。补充内容以超过分块阈值。"

        chunks = svc._split_long_text(long_text, chunk_size=800, overlap=100, section_title="测试")

        assert len(chunks) >= 2, f"Expected >=2 chunks for {len(long_text)}-char text, got {len(chunks)}"
        # 每个 chunk 末尾尽量落在 。上
        for c in chunks[:-1]:  # 最后一个可能不完整
            text = c["text"]
            # chunk 末尾应该是 。！？； 或自然边界
            last_char = text[-1] if text else ""
            assert last_char in "。！？；\n  ", f"Chunk ends with unexpected char: ...{text[-10:]}"

        # 不应出现大量碎片
        assert len(chunks) <= 10, f"Too many fragments: {len(chunks)}"

    def test_no_tiny_fragments(self):
        svc = KnowledgeChunkingService()
        long_text = "。" * 5000  # 全是句号
        chunks = svc._split_long_text(long_text, chunk_size=800, overlap=100, section_title="测试", min_chunk_chars=60)
        # 不应产生大量极短碎片
        short_count = sum(1 for c in chunks if len(c["text"]) < 60)
        assert short_count == 0, f"Found {short_count} short fragments"


class TestProfileConfig:
    """Profile 配置测试。"""

    def test_project_doc_smaller_than_paper(self):
        from app.services.knowledge_chunking_service import _get_chunk_profile
        paper_profile = _get_chunk_profile("paper")
        doc_profile = _get_chunk_profile("project_doc")
        assert doc_profile["chunk_size"] < paper_profile["chunk_size"], (
            f"project_doc chunk_size ({doc_profile['chunk_size']}) should be < paper ({paper_profile['chunk_size']})"
        )

    def test_explicit_overrides_profile(self):
        """显式传入 chunk_size 时优先使用显式参数。"""
        svc = KnowledgeChunkingService()
        chunks = svc.chunk(CN_WEEKLY_REPORT, source_type="project_doc", chunk_size=300, overlap=50)
        # 用很小的 chunk_size + 较长的文本 → 应切出更多块
        assert len(chunks) >= 3, f"With chunk_size=300, expected >=3 chunks, got {len(chunks)}"

    def test_weekly_report_profile(self):
        from app.services.knowledge_chunking_service import _get_chunk_profile
        wr = _get_chunk_profile("weekly_report")
        assert wr["chunk_size"] == 850
        assert wr["strategy"] == "heading_first"


class TestChunkQualityReport:
    """chunk_quality_report 测试。"""

    def test_basic_report(self):
        pages = make_pages()
        svc = KnowledgeChunkingService()
        chunks = svc.chunk_pages(pages, chunk_size=2400, overlap=400)
        report = svc.chunk_quality_report(chunks)

        assert report["chunk_count"] == len(chunks)
        assert report["avg_chunk_chars"] > 0
        assert report["max_chunk_chars"] > 0
        assert report["reference_chunk_count"] > 0
        assert report["table_chunk_count"] > 0
        assert 0 <= report["section_title_coverage"] <= 1

    def test_over_size_detection(self):
        """超 size chunks 应被检测。"""
        svc = KnowledgeChunkingService()
        # 用很小的 chunk_size 强制产生 oversize
        pages = [{
            "page_num": 1,
            "blocks": [{"block_type": "paragraph", "text": "abc def" * 1000}],
        }]
        chunks = svc.chunk_pages(pages, chunk_size=1000, overlap=100)
        report = svc.chunk_quality_report(chunks)
        # 如果 chunk_size=1000 但没有被进一步拆分，检测到 oversize
        if report["chunks_over_size_count"] > 0:
            assert report["max_chunk_chars"] > 1000

    def test_empty_report(self):
        svc = KnowledgeChunkingService()
        report = svc.chunk_quality_report([])
        assert report["chunk_count"] == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
