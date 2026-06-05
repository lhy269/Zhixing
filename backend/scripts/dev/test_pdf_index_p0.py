"""
P0 测试：PDF 索引内存安全重构

测试三个 PDF 文件的索引功能。
"""

import os
import sys
import logging
import io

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

from app.tools.document.pdf_index_estimator import pdf_index_estimator_tool
from app.tools.document.pdf_chunker import pdf_chunker_tool
from app.core.config import settings

# 测试 PDF 文件路径
PDF_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "uploads", "pdfs")

# 三个测试 PDF 文件
TEST_PDFS = [
    "0c75394c_Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf",
    "Yin 等 - 2026 - Towards open-set intrusion recognition in railway environments Multi-task learning meets fiber-opti.pdf",
    "Zhao 等 - 2025 - Unified self-training framework for open-set semi-supervised event recognition in distributed optica.pdf",
]


def test_pdf_estimator():
    """测试 PDF 预估功能"""
    print("\n" + "=" * 60)
    print("测试 1: PDF 预估功能")
    print("=" * 60)

    for pdf_name in TEST_PDFS:
        pdf_path = os.path.join(PDF_DIR, pdf_name)
        print(f"\n[PDF] 测试文件: {pdf_name}")

        if not os.path.exists(pdf_path):
            print(f"  [FAIL] 文件不存在")
            continue

        result = pdf_index_estimator_tool.run(pdf_path=pdf_path)

        if result.success:
            data = result.data
            print(f"  [OK] 预估成功:")
            print(f"     文件大小: {data['file_size_mb']} MB")
            print(f"     页数: {data['page_count']}")
            print(f"     预计 chunks: {data['estimated_chunks']}")
            print(f"     超过阈值: {data['exceeds_threshold']}")
            if data['warnings']:
                print(f"     [WARN] 警告: {data['warnings']}")
        else:
            print(f"  [FAIL] 预估失败: {result.error}")


def test_pdf_chunker():
    """测试 PDF 分块功能"""
    print("\n" + "=" * 60)
    print("测试 2: PDF 分块功能（分批处理）")
    print("=" * 60)

    for pdf_name in TEST_PDFS:
        pdf_path = os.path.join(PDF_DIR, pdf_name)
        print(f"\n[PDF] 测试文件: {pdf_name}")

        if not os.path.exists(pdf_path):
            print(f"  [FAIL] 文件不存在")
            continue

        # 测试分批生成器
        total_chunks = 0
        batch_count = 0

        print(f"  开始分批处理...")

        for batch in pdf_chunker_tool.chunk_generator(
            paper_id="test_paper",
            pdf_path=pdf_path,
            chunk_size=settings.MAX_CHARS_PER_CHUNK,
            batch_size=settings.CHUNK_BATCH_SIZE,
        ):
            batch_count += 1
            total_chunks += len(batch)
            print(f"     批次 {batch_count}: {len(batch)} chunks")

            # 检查 chunk 内容
            for chunk in batch[:2]:  # 只显示前 2 个
                text_preview = chunk["text"][:100] + "..." if len(chunk["text"]) > 100 else chunk["text"]
                print(f"       - 页 {chunk.get('page_start', '?')}: {text_preview}")

            # 限制测试，只处理前 3 批
            if batch_count >= 3:
                print(f"     ... 限制测试，跳过剩余批次")
                break

        print(f"  [OK] 测试完成: {batch_count} 批次, {total_chunks} chunks")


def test_config():
    """测试配置常量"""
    print("\n" + "=" * 60)
    print("测试 3: 配置常量")
    print("=" * 60)

    print(f"  MAX_PDF_SIZE_MB: {settings.MAX_PDF_SIZE_MB}")
    print(f"  MAX_PAGES_PER_INDEX: {settings.MAX_PAGES_PER_INDEX}")
    print(f"  MAX_CHUNKS_PER_PAPER: {settings.MAX_CHUNKS_PER_PAPER}")
    print(f"  CHUNK_BATCH_SIZE: {settings.CHUNK_BATCH_SIZE}")
    print(f"  EMBEDDING_BATCH_SIZE: {settings.EMBEDDING_BATCH_SIZE}")
    print(f"  MAX_CHARS_PER_CHUNK: {settings.MAX_CHARS_PER_CHUNK}")
    print(f"  PDF_INDEX_CONCURRENCY: {settings.PDF_INDEX_CONCURRENCY}")


if __name__ == "__main__":
    print("=" * 60)
    print("P0 测试: PDF 索引内存安全重构")
    print("=" * 60)

    # 测试配置
    test_config()

    # 测试预估
    test_pdf_estimator()

    # 测试分块
    test_pdf_chunker()

    print("\n" + "=" * 60)
    print("所有测试完成!")
    print("=" * 60)
