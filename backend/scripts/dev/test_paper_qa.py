"""
Paper QA 测试

测试单篇文献问答功能。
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
from app.services.paper_qa_service import PaperQAService
from app.repositories.paper_repo import PaperRepository


def test_paper_qa():
    """测试 Paper QA"""
    print("\n" + "=" * 60)
    print("测试: Paper QA")
    print("=" * 60)

    db = SessionLocal()

    try:
        # 查找一个已有的论文
        paper_repo = PaperRepository(db)
        papers = paper_repo.get_by_workspace("default")

        if not papers:
            print("  [SKIP] 没有找到论文，请先上传并索引一篇论文")
            return

        paper = papers[0]
        print(f"  [INFO] 使用论文: {paper.title[:50]}...")
        print(f"  [INFO] 论文 ID: {paper.id}")

        # 测试问答
        qa_service = PaperQAService(db)

        question = "这篇论文的主要方法是什么？"
        print(f"\n  [QUESTION] {question}")

        result = qa_service.ask(
            paper_id=paper.id,
            question=question,
            workspace_id="default",
            top_k=3,
        )

        if result["success"]:
            print(f"\n  [OK] 问答成功:")
            print(f"     回答: {result['answer'][:200]}...")
            print(f"     检索 chunks: {result['retrieved_chunks']}")
            print(f"     来源: {result['sources']}")
        else:
            print(f"  [FAIL] 问答失败: {result['error']}")

        # 查询对话历史
        print(f"\n  [INFO] 查询对话历史...")
        conversations = qa_service.get_paper_conversation(paper.id)
        print(f"  [OK] 对话记录数: {len(conversations)}")

    except Exception as e:
        print(f"  [ERROR] {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    print("=" * 60)
    print("Paper QA 测试")
    print("=" * 60)

    # 测试 Paper QA
    test_paper_qa()

    print("\n" + "=" * 60)
    print("测试完成!")
    print("=" * 60)
