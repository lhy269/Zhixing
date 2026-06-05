"""
WorkflowSession 测试

测试工作流会话功能。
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
from app.repositories.workflow_session_repo import WorkflowSessionRepository


def test_workflow_session():
    """测试 WorkflowSession"""
    print("\n" + "=" * 60)
    print("测试: WorkflowSession")
    print("=" * 60)

    db = SessionLocal()

    try:
        repo = WorkflowSessionRepository(db)

        # 1. 获取或创建会话
        print("\n  [1] 获取或创建会话...")
        session = repo.get_or_create("test-workspace")
        print(f"  [OK] 会话创建成功:")
        print(f"     ID: {session.id}")
        print(f"     workspace_id: {session.workspace_id}")
        print(f"     current_stage: {session.current_stage}")

        # 2. 更新阶段
        print("\n  [2] 更新阶段...")
        repo.update_stage(session.id, "search")
        db.commit()
        session = repo.get_by_id(session.id)
        print(f"  [OK] 阶段更新成功: {session.current_stage}")

        # 3. 更新意图
        print("\n  [3] 更新意图...")
        repo.update_intent(session.id, "paper_search")
        db.commit()
        session = repo.get_by_id(session.id)
        print(f"  [OK] 意图更新成功: {session.last_user_intent}")

        # 4. 添加论文
        print("\n  [4] 添加论文...")
        repo.add_paper(session.id, "paper-001")
        repo.add_paper(session.id, "paper-002")
        db.commit()
        session = repo.get_by_id(session.id)
        print(f"  [OK] 论文添加成功: {session.active_paper_ids}")

        # 5. 移除论文
        print("\n  [5] 移除论文...")
        repo.remove_paper(session.id, "paper-001")
        db.commit()
        session = repo.get_by_id(session.id)
        print(f"  [OK] 论文移除成功: {session.active_paper_ids}")

        # 6. 查询会话
        print("\n  [6] 查询会话...")
        session = repo.get_by_workspace("test-workspace")
        print(f"  [OK] 会话查询成功:")
        print(f"     ID: {session.id}")
        print(f"     current_stage: {session.current_stage}")
        print(f"     last_user_intent: {session.last_user_intent}")
        print(f"     active_paper_ids: {session.active_paper_ids}")

        # 清理
        db.delete(session)
        db.commit()

    except Exception as e:
        print(f"  [ERROR] {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    print("=" * 60)
    print("WorkflowSession 测试")
    print("=" * 60)

    # 测试 WorkflowSession
    test_workflow_session()

    print("\n" + "=" * 60)
    print("测试完成!")
    print("=" * 60)
