"""
AgentRun / ToolCall 持久化测试

测试 Agent 运行记录和工具调用记录的持久化功能。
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
from app.models.agent_run import AgentRun
from app.models.tool_call import ToolCall
from app.repositories.agent_run_repo import AgentRunRepository
from app.repositories.tool_call_repo import ToolCallRepository
from app.agents.supervisor import supervisor


def test_agent_run_creation():
    """测试 AgentRun 创建"""
    print("\n" + "=" * 60)
    print("测试 1: AgentRun 创建")
    print("=" * 60)

    db = SessionLocal()

    try:
        agent_run_repo = AgentRunRepository(db)

        # 创建 AgentRun
        agent_run = AgentRun(
            id="test-run-001",
            workspace_id="test-workspace",
            stage="chat",
            input_message="搜索分布式光纤传感",
            status="running",
        )
        agent_run_repo.create(agent_run)
        db.commit()

        # 查询
        run = agent_run_repo.get_by_id("test-run-001")
        if run:
            print(f"  [OK] AgentRun 创建成功:")
            print(f"     ID: {run.id}")
            print(f"     workspace_id: {run.workspace_id}")
            print(f"     stage: {run.stage}")
            print(f"     status: {run.status}")
        else:
            print(f"  [FAIL] AgentRun 创建失败")

        # 清理
        db.delete(run)
        db.commit()

    except Exception as e:
        print(f"  [ERROR] {e}")
        db.rollback()
    finally:
        db.close()


def test_tool_call_creation():
    """测试 ToolCall 创建"""
    print("\n" + "=" * 60)
    print("测试 2: ToolCall 创建")
    print("=" * 60)

    db = SessionLocal()

    try:
        # 先创建 AgentRun
        agent_run_repo = AgentRunRepository(db)
        agent_run = AgentRun(
            id="test-run-002",
            workspace_id="test-workspace",
            stage="chat",
            input_message="测试",
            status="running",
        )
        agent_run_repo.create(agent_run)

        # 创建 ToolCall
        tool_call_repo = ToolCallRepository(db)
        tool_call = ToolCall(
            id="test-call-001",
            agent_run_id="test-run-002",
            tool_name="openalex_search",
            tool_input={"query": "test", "max_results": 10},
            status="success",
            latency_ms=150,
        )
        tool_call_repo.create(tool_call)
        db.commit()

        # 查询
        call = tool_call_repo.get_by_id("test-call-001")
        if call:
            print(f"  [OK] ToolCall 创建成功:")
            print(f"     ID: {call.id}")
            print(f"     agent_run_id: {call.agent_run_id}")
            print(f"     tool_name: {call.tool_name}")
            print(f"     status: {call.status}")
            print(f"     latency_ms: {call.latency_ms}")
        else:
            print(f"  [FAIL] ToolCall 创建失败")

        # 查询关联的 ToolCall
        calls = tool_call_repo.get_by_agent_run("test-run-002")
        print(f"  [INFO] 关联的 ToolCall 数量: {len(calls)}")

        # 清理
        db.delete(call)
        db.delete(agent_run)
        db.commit()

    except Exception as e:
        print(f"  [ERROR] {e}")
        db.rollback()
    finally:
        db.close()


def test_supervisor_with_persistence():
    """测试 Supervisor 持久化"""
    print("\n" + "=" * 60)
    print("测试 3: Supervisor 持久化")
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

        # 查询 AgentRun
        if result.agent_run_id:
            agent_run_repo = AgentRunRepository(db)
            run = agent_run_repo.get_by_id(result.agent_run_id)
            if run:
                print(f"  [OK] AgentRun 记录已保存:")
                print(f"     ID: {run.id}")
                print(f"     status: {run.status}")
                print(f"     intent: {run.intent}")

                # 查询 ToolCall
                tool_call_repo = ToolCallRepository(db)
                calls = tool_call_repo.get_by_agent_run(run.id)
                print(f"  [INFO] 关联的 ToolCall 数量: {len(calls)}")
            else:
                print(f"  [FAIL] AgentRun 记录未找到")

        # 清理（可选）
        # if result.agent_run_id:
        #     run = agent_run_repo.get_by_id(result.agent_run_id)
        #     if run:
        #         db.delete(run)
        #         db.commit()

    except Exception as e:
        print(f"  [ERROR] {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    print("=" * 60)
    print("AgentRun / ToolCall 持久化测试")
    print("=" * 60)

    # 测试 1: AgentRun 创建
    test_agent_run_creation()

    # 测试 2: ToolCall 创建
    test_tool_call_creation()

    # 测试 3: Supervisor 持久化
    test_supervisor_with_persistence()

    print("\n" + "=" * 60)
    print("所有测试完成!")
    print("=" * 60)
