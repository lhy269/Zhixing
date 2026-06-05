"""
PDF 索引完整 Case 测试

测试完整的索引流程：预估 → markdown → chunks → DB → embedding
"""

import os
import sys
import io
import logging
import uuid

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

from app.db.session import SessionLocal
from app.models.paper import Paper
from app.models.workspace import Workspace
from app.services.paper_index_service import PaperIndexService
from app.tools.document.pdf_index_estimator import pdf_index_estimator_tool
from app.tools.document.pdf_to_markdown import pdf_to_markdown_tool
from app.tools.document.pdf_chunker import pdf_chunker_tool
from app.core.config import settings

# 测试 PDF 文件路径
PDF_DIR = os.path.join(backend_dir, "uploads", "pdfs")

# 测试 PDF 文件
TEST_PDF = "0c75394c_Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf"


def test_step1_estimate():
    """步骤 1: PDF 预估"""
    print("\n" + "=" * 60)
    print("步骤 1: PDF 预估")
    print("=" * 60)

    pdf_path = os.path.join(PDF_DIR, TEST_PDF)
    print(f"\n[PDF] 测试文件: {TEST_PDF}")

    if not os.path.exists(pdf_path):
        print(f"  [FAIL] 文件不存在")
        return None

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
        return data
    else:
        print(f"  [FAIL] 预估失败: {result.error}")
        return None


def test_step2_markdown_streaming():
    """步骤 2: PDF 转 Markdown（流式）"""
    print("\n" + "=" * 60)
    print("步骤 2: PDF → Markdown（流式）")
    print("=" * 60)

    pdf_path = os.path.join(PDF_DIR, TEST_PDF)
    print(f"\n[PDF] 测试文件: {TEST_PDF}")

    if not os.path.exists(pdf_path):
        print(f"  [FAIL] 文件不存在")
        return

    # 测试流式生成器
    page_count = 0
    total_chars = 0
    pages_with_images = 0

    print("  开始流式处理...")

    for page_data in pdf_to_markdown_tool.iter_pages(pdf_path):
        page_count += 1
        total_chars += page_data["char_count"]

        if page_data["has_image"]:
            pages_with_images += 1

        # 显示前 3 页
        if page_count <= 3:
            print(f"     页 {page_data['page_num']}: {page_data['char_count']} 字符, "
                  f"图片: {page_data['has_image']}")

    print(f"  [OK] 测试完成:")
    print(f"     总页数: {page_count}")
    print(f"     总字符数: {total_chars}")
    print(f"     平均每页: {total_chars // page_count} 字符")
    print(f"     包含图片的页: {pages_with_images}")


def test_step3_chunking_streaming():
    """步骤 3: PDF 切分（流式）"""
    print("\n" + "=" * 60)
    print("步骤 3: PDF → Chunks（流式）")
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
    chunk_sizes = []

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

        # 收集章节标题和 chunk 大小
        for chunk in batch:
            if chunk.get("section_title"):
                section_titles.add(chunk["section_title"].strip())
            chunk_sizes.append(len(chunk["text"]))

        # 显示前 2 个批次
        if batch_count <= 2:
            for chunk in batch[:2]:
                print(f"     chunk {chunk['chunk_index']}: "
                      f"页 {chunk.get('page_start', '?')}, "
                      f"章节: {chunk.get('section_title', 'N/A')[:20]}, "
                      f"大小: {len(chunk['text'])} 字符")

    # 统计 chunk 大小
    if chunk_sizes:
        avg_size = sum(chunk_sizes) / len(chunk_sizes)
        min_size = min(chunk_sizes)
        max_size = max(chunk_sizes)

        print(f"  [OK] 测试完成:")
        print(f"     总 chunks: {total_chunks}")
        print(f"     总批次: {batch_count}")
        print(f"     平均大小: {avg_size:.0f} 字符")
        print(f"     最小: {min_size} 字符")
        print(f"     最大: {max_size} 字符")
        print(f"     检测到的章节: {list(section_titles)[:5]}")


def test_step4_full_index():
    """步骤 4: 完整索引流程"""
    print("\n" + "=" * 60)
    print("步骤 4: 完整索引流程")
    print("=" * 60)

    pdf_path = os.path.join(PDF_DIR, TEST_PDF)
    print(f"\n[PDF] 测试文件: {TEST_PDF}")

    if not os.path.exists(pdf_path):
        print(f"  [FAIL] 文件不存在")
        return

    db = SessionLocal()

    try:
        # 创建测试工作区和论文
        import uuid
        workspace = Workspace(
            id=str(uuid.uuid4()),
            name="Case 测试工作区",
            description="用于测试完整索引流程"
        )
        db.add(workspace)
        db.flush()

        paper = Paper(
            id=str(uuid.uuid4()),
            workspace_id=workspace.id,
            title=TEST_PDF.replace(".pdf", ""),
            pdf_path=pdf_path,
        )
        db.add(paper)
        db.flush()

        print(f"  [INFO] 创建论文 ID: {paper.id}")

        # 测试索引
        service = PaperIndexService(db)
        result = service.index_paper(paper.id)

        if result["success"]:
            print(f"  [OK] 索引成功:")
            print(f"     chunks 数量: {result['chunks_indexed']}")
            print(f"     批次数量: {result['batch_count']}")
            print(f"     耗时: {result['elapsed_seconds']}s")
            if result.get("warnings"):
                print(f"     [WARN] 警告: {result['warnings']}")
        else:
            print(f"  [FAIL] 索引失败: {result['error']}")

        # 清理测试数据
        db.rollback()

    except Exception as e:
        print(f"\n[ERROR] 测试异常: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    print("=" * 60)
    print("PDF 索引完整 Case 测试")
    print("=" * 60)

    # 步骤 1: PDF 预估
    estimate_data = test_step1_estimate()

    # 步骤 2: PDF 转 Markdown
    test_step2_markdown_streaming()

    # 步骤 3: PDF 切分
    test_step3_chunking_streaming()

    # 步骤 4: 完整索引（可选，需要数据库）
    # test_step4_full_index()

    print("\n" + "=" * 60)
    print("所有测试完成!")
    print("=" * 60)
