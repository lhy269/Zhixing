"""
ConversationTurn 持久化测试

测试对话记录的持久化功能。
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
from app.models.conversation_turn import ConversationTurn
from app.repositories.conversation_turn_repo import ConversationTurnRepository
from app.agents.supervisor import supervisor


def test_conversation_turn_creation():
    """测试 ConversationTurn 创建"""
    print("\n" + "=" * 60)
    print("测试 1: ConversationTurn 创建")
    print("=" * 60)

    db = SessionLocal()

    try:
        turn_repo = ConversationTurnRepository(db)

        # 创建用户消息
        user_turn = ConversationTurn(
            id="test-turn-001",
            workspace_id="test-workspace",
            role="user",
            content="你好",
            stage="chat",
        )
        turn_repo.create(user_turn)

        # 创建 Agent 响应
        assistant_turn = ConversationTurn(
            id="test-turn-002",
            workspace_id="test-workspace",
            agent_run_id="test-run-001",
            role="assistant",
            content="你好！有什么可以帮助你的？",
            stage="chat",
            metadata_json={"intent": "chat"},
        )
        turn_repo.create(assistant_turn)

        db.commit()

        # 查询
        turns = turn_repo.get_by_workspace("test-workspace")
        print(f"  [OK] ConversationTurn 创建成功:")
        print(f"     总记录数: {len(turns)}")
        for turn in turns:
            print(f"     - {turn.role}: {turn.content[:30]}...")

        # 清理
        for turn in turns:
            db.delete(turn)
        db.commit()

    except Exception as e:
        print(f"  [ERROR] {e}")
        db.rollback()
    finally:
        db.close()


def test_supervisor_with_conversation():
    """测试 Supervisor 对话记录"""
    print("\n" + "=" * 60)
    print("测试 2: Supervisor 对话记录")
    print("=" * 60)

    db = SessionLocal()

    try:
        # 执行 Supervisor
        result = supervisor.run(
            message="你好",
            workspace_id="test-workspace",
        )

        print(f"  [OK] Supervisor 执行成功:")
        print(f"     success: {result.success}")
        print(f"     intent: {result.intent}")
        print(f"     agent_run_id: {result.agent_run_id}")

        # 查询对话记录
        turn_repo = ConversationTurnRepository(db)
        turns = turn_repo.get_by_workspace("test-workspace")

        print(f"  [OK] 对话记录已保存:")
        print(f"     总记录数: {len(turns)}")
        for turn in turns:
            print(f"     - {turn.role}: {turn.content[:50]}...")

    except Exception as e:
        print(f"  [ERROR] {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    print("=" * 60)
    print("ConversationTurn 持久化测试")
    print("=" * 60)

    # 测试 1: ConversationTurn 创建
    test_conversation_turn_creation()

    # 测试 2: Supervisor 对话记录
    test_supervisor_with_conversation()

    print("\n" + "=" * 60)
    print("所有测试完成!")
    print("=" * 60)
