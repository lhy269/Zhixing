"""
PDF 流式处理测试

测试流式处理：PDF → markdown → chunks → DB → embedding
"""

import os
import sys
import io
import logging

# 设置标准输出编码为 utf-8
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# 设置日志级别
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# 添加项目路径
backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, backend_dir)

from app.tools.document.pdf_to_markdown import pdf_to_markdown_tool
from app.tools.document.pdf_chunker import pdf_chunker_tool
from app.core.config import settings

# 测试 PDF 文件路径
PDF_DIR = os.path.join(backend_dir, "uploads", "pdfs")

# 测试 PDF 文件
TEST_PDF = "0c75394c_Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf"


def test_pdf_to_markdown_streaming():
    """测试 PDF 转 Markdown 流式处理"""
    print("\n" + "=" * 60)
    print("测试 1: PDF → Markdown 流式处理")
    print("=" * 60)

    pdf_path = os.path.join(PDF_DIR, TEST_PDF)
    print(f"\n[PDF] 测试文件: {TEST_PDF}")

    if not os.path.exists(pdf_path):
        print(f"  [FAIL] 文件不存在")
        return

    # 测试流式生成器
    page_count = 0
    total_chars = 0

    print("  开始流式处理...")

    for page_data in pdf_to_markdown_tool.iter_pages(pdf_path):
        page_count += 1
        total_chars += page_data["char_count"]

        if page_count <= 3:
            print(f"     页 {page_data['page_num']}: {page_data['char_count']} 字符, "
                  f"图片: {page_data['has_image']}")

        # 限制测试，只处理前 5 页
        if page_count >= 5:
            print("     ... 限制测试，跳过剩余页面")
            break

    print(f"  [OK] 测试完成: {page_count} 页, {total_chars} 字符")


def test_pdf_chunker_streaming():
    """测试 PDF 切分流式处理"""
    print("\n" + "=" * 60)
    print("测试 2: PDF → Chunks 流式处理")
    print("=" * 60)

    pdf_path = os.path.join(PDF_DIR, TEST_PDF)
    print(f"\n[PDF] 测试文件: {TEST_PDF}")

    if not os.path.exists(pdf_path):
        print(f"  [FAIL] 文件不存在")
        return

    # 测试流式生成器
    total_chunks = 0
    batch_count = 0
    section_titles = set()

    print("  开始流式处理...")

    for batch in pdf_chunker_tool.chunk_generator(
        paper_id="test",
        pdf_path=pdf_path,
        chunk_size=settings.MAX_CHARS_PER_CHUNK,
        overlap=settings.CHUNK_OVERLAP_CHARS,
        batch_size=settings.CHUNK_BATCH_SIZE,
    ):
        batch_count += 1
        total_chunks += len(batch)

        # 收集章节标题
        for chunk in batch:
            if chunk.get("section_title"):
                section_titles.add(chunk["section_title"])

        # 显示前 2 个 chunk
        if batch_count <= 2:
            for chunk in batch[:2]:
                print(f"     chunk {chunk['chunk_index']}: "
                      f"页 {chunk.get('page_start', '?')}, "
                      f"章节: {chunk.get('section_title', 'N/A')[:30]}, "
                      f"大小: {len(chunk['text'])} 字符")

        # 限制测试，只处理前 3 批
        if batch_count >= 3:
            print("     ... 限制测试，跳过剩余批次")
            break

    print(f"  [OK] 测试完成: {batch_count} 批次, {total_chunks} chunks")
    print(f"  [INFO] 检测到的章节: {list(section_titles)[:5]}")


def test_config():
    """测试配置常量"""
    print("\n" + "=" * 60)
    print("测试 3: 配置常量")
    print("=" * 60)

    print(f"  MAX_PDF_SIZE_MB: {settings.MAX_PDF_SIZE_MB}")
    print(f"  MAX_CHUNKS_PER_PAPER: {settings.MAX_CHUNKS_PER_PAPER}")
    print(f"  CHUNK_BATCH_SIZE: {settings.CHUNK_BATCH_SIZE}")
    print(f"  EMBEDDING_BATCH_SIZE: {settings.EMBEDDING_BATCH_SIZE}")
    print(f"  MAX_CHARS_PER_CHUNK: {settings.MAX_CHARS_PER_CHUNK}")
    print(f"  CHUNK_OVERLAP_CHARS: {settings.CHUNK_OVERLAP_CHARS}")
    print(f"  MAX_CHARS_PER_PAGE: {settings.MAX_CHARS_PER_PAGE}")
    print(f"  USE_MULTIMODAL: {settings.USE_MULTIMODAL}")
    print(f"  MIMO_VISION_MODEL: {settings.MIMO_VISION_MODEL}")


if __name__ == "__main__":
    print("=" * 60)
    print("PDF 流式处理测试")
    print("=" * 60)

    # 测试配置
    test_config()

    # 测试 PDF 转 Markdown
    test_pdf_to_markdown_streaming()

    # 测试 PDF 切分
    test_pdf_chunker_streaming()

    print("\n" + "=" * 60)
    print("所有测试完成!")
    print("=" * 60)
