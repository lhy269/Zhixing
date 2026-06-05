"""
P0 完整测试：PDF 索引全流程

测试完整的索引流程：预估 → 分块 → 写 DB → embedding。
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

from app.db.session import SessionLocal
from app.models.paper import Paper
from app.models.workspace import Workspace
from app.services.paper_index_service import PaperIndexService
from app.tools.document.pdf_index_estimator import pdf_index_estimator_tool
from app.core.config import settings

# 测试 PDF 文件路径
PDF_DIR = os.path.join(backend_dir, "uploads", "pdfs")

# 三个测试 PDF 文件
TEST_PDFS = [
    "0c75394c_Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf",
    "Yin 等 - 2026 - Towards open-set intrusion recognition in railway environments Multi-task learning meets fiber-opti.pdf",
    "Zhao 等 - 2025 - Unified self-training framework for open-set semi-supervised event recognition in distributed optica.pdf",
]


def create_test_workspace_and_paper(db, pdf_name):
    """创建测试工作区和论文"""
    import uuid

    # 创建工作区
    workspace = Workspace(
        id=str(uuid.uuid4()),
        name="P0 测试工作区",
        description="用于测试 PDF 索引功能"
    )
    db.add(workspace)
    db.flush()

    # 创建论文
    pdf_path = os.path.join(PDF_DIR, pdf_name)
    paper = Paper(
        id=str(uuid.uuid4()),
        workspace_id=workspace.id,
        title=pdf_name.replace(".pdf", ""),
        pdf_path=pdf_path,
    )
    db.add(paper)
    db.flush()

    return workspace, paper


def test_full_index():
    """测试完整索引流程"""
    print("\n" + "=" * 60)
    print("P0 完整测试: PDF 索引全流程")
    print("=" * 60)

    db = SessionLocal()

    try:
        for pdf_name in TEST_PDFS:
            print(f"\n[PDF] 测试文件: {pdf_name}")

            pdf_path = os.path.join(PDF_DIR, pdf_name)
            if not os.path.exists(pdf_path):
                print(f"  [FAIL] 文件不存在")
                continue

            # 创建测试数据
            workspace, paper = create_test_workspace_and_paper(db, pdf_name)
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
    test_full_index()
    print("\n" + "=" * 60)
    print("测试完成!")
    print("=" * 60)
