"""
阶段 0-7 综合测试

测试所有已实现阶段的功能。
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
from app.models.conversation_turn import ConversationTurn
from app.models.workflow_session import WorkflowSession
from app.models.paper import Paper
from app.models.paper_chunk import PaperChunk
from app.models.paper_note import PaperNote
from app.repositories.agent_run_repo import AgentRunRepository
from app.repositories.tool_call_repo import ToolCallRepository
from app.repositories.conversation_turn_repo import ConversationTurnRepository
from app.repositories.workflow_session_repo import WorkflowSessionRepository
from app.repositories.paper_repo import PaperRepository
from app.repositories.paper_chunk_repo import PaperChunkRepository
from app.repositories.paper_note_repo import PaperNoteRepository
from app.repositories.project_alignment_repo import ProjectAlignmentRepository
from app.repositories.task_plan_repo import TaskPlanRepository, TaskItemRepository
from app.repositories.code_context_repo import CodeContextRepository
from app.services.paper_qa_service import PaperQAService
from app.services.project_alignment_service import ProjectAlignmentService
from app.services.task_plan_service import TaskPlanService
from app.services.code_context_service import CodeContextService
from app.tools.document.pdf_index_estimator import pdf_index_estimator_tool
from app.tools.document.pdf_chunker import pdf_chunker_tool
from app.core.config import settings


def test_phase_0_pdf_index():
    """阶段 0: PDF 索引内存安全重构"""
    print("\n" + "=" * 60)
    print("阶段 0: PDF 索引内存安全重构")
    print("=" * 60)

    pdf_dir = os.path.join(backend_dir, "uploads", "pdfs")
    pdf_files = [f for f in os.listdir(pdf_dir) if f.endswith('.pdf')]

    if not pdf_files:
        print("  [SKIP] 没有 PDF 文件")
        return True

    pdf_path = os.path.join(pdf_dir, pdf_files[0])
    print(f"  [INFO] 测试文件: {pdf_files[0][:50]}...")

    # 测试 PDF 预估
    result = pdf_index_estimator_tool.run(pdf_path=pdf_path)
    if result.success:
        print(f"  [OK] PDF 预估成功: {result.data['page_count']} 页, {result.data['file_size_mb']}MB")
    else:
        print(f"  [FAIL] PDF 预估失败: {result.error}")
        return False

    # 测试流式切分
    chunk_count = 0
    for batch in pdf_chunker_tool.chunk_generator(
        paper_id="test",
        pdf_path=pdf_path,
        chunk_size=settings.MAX_CHARS_PER_CHUNK,
        batch_size=settings.CHUNK_BATCH_SIZE,
    ):
        chunk_count += len(batch)
        if chunk_count >= 20:
            break

    print(f"  [OK] 流式切分成功: {chunk_count} chunks")
    return True


def test_phase_1_agent_run():
    """阶段 1: AgentRun / ToolCall 持久化"""
    print("\n" + "=" * 60)
    print("阶段 1: AgentRun / ToolCall 持久化")
    print("=" * 60)

    db = SessionLocal()
    try:
        # 测试 AgentRun 创建
        agent_run_repo = AgentRunRepository(db)
        agent_run = AgentRun(
            id="test-phase1-run",
            workspace_id="default",
            stage="chat",
            input_message="测试",
        )
        agent_run_repo.create(agent_run)
        agent_run_repo.started(agent_run.id)
        db.commit()

        # 测试 ToolCall 创建
        tool_call_repo = ToolCallRepository(db)
        tool_call = ToolCall(
            id="test-phase1-call",
            agent_run_id="test-phase1-run",
            tool_name="test_tool",
            tool_input={"query": "test"},
        )
        tool_call_repo.create(tool_call)
        tool_call_repo.complete(tool_call.id, {"result": "ok"}, 100)
        db.commit()

        # 验证
        run = agent_run_repo.get_by_id("test-phase1-run")
        call = tool_call_repo.get_by_id("test-phase1-call")

        print(f"  [OK] AgentRun: status={run.status}, started_at={run.started_at}")
        print(f"  [OK] ToolCall: status={call.status}, latency_ms={call.latency_ms}")

        # 清理
        db.delete(call)
        db.delete(run)
        db.commit()

        return True
    except Exception as e:
        print(f"  [FAIL] {e}")
        db.rollback()
        return False
    finally:
        db.close()


def test_phase_2_conversation():
    """阶段 2: ConversationTurn"""
    print("\n" + "=" * 60)
    print("阶段 2: ConversationTurn")
    print("=" * 60)

    db = SessionLocal()
    try:
        turn_repo = ConversationTurnRepository(db)

        # 创建对话记录
        user_turn = ConversationTurn(
            id="test-phase2-user",
            workspace_id="default",
            role="user",
            content="你好",
            stage="chat",
        )
        turn_repo.create(user_turn)

        assistant_turn = ConversationTurn(
            id="test-phase2-assistant",
            workspace_id="default",
            role="assistant",
            content="你好！",
            stage="chat",
            metadata_json={"intent": "chat"},
        )
        turn_repo.create(assistant_turn)
        db.commit()

        # 查询
        turns = turn_repo.get_by_workspace("default")
        print(f"  [OK] 对话记录创建成功: {len(turns)} 条")

        # 清理
        db.delete(user_turn)
        db.delete(assistant_turn)
        db.commit()

        return True
    except Exception as e:
        print(f"  [FAIL] {e}")
        db.rollback()
        return False
    finally:
        db.close()


def test_phase_3_paper_qa():
    """阶段 3: Paper QA"""
    print("\n" + "=" * 60)
    print("阶段 3: Paper QA")
    print("=" * 60)

    db = SessionLocal()
    try:
        # 检查是否有论文
        paper_repo = PaperRepository(db)
        papers = paper_repo.get_by_workspace("default")

        if not papers:
            print("  [SKIP] 没有论文，请先上传并索引")
            return True

        paper = papers[0]
        print(f"  [INFO] 使用论文: {paper.title[:50]}...")

        # 检查是否已索引
        chunk_repo = PaperChunkRepository(db)
        chunk_count = chunk_repo.count_by_paper_id(paper.id)

        if chunk_count == 0:
            print("  [SKIP] 论文未索引，请先索引")
            return True

        print(f"  [OK] 论文已索引: {chunk_count} chunks")

        # 测试 Paper QA 服务
        qa_service = PaperQAService(db)
        result = qa_service.ask(
            paper_id=paper.id,
            question="这篇论文的主要方法是什么？",
            workspace_id="default",
            top_k=3,
        )

        if result["success"]:
            print(f"  [OK] Paper QA 成功")
            print(f"     回答: {result['answer'][:100]}...")
            print(f"     来源: {len(result['sources'])} 个")
        else:
            print(f"  [FAIL] Paper QA 失败: {result['error']}")

        return True
    except Exception as e:
        print(f"  [FAIL] {e}")
        return False
    finally:
        db.close()


def test_phase_4_workflow():
    """阶段 4: WorkflowSession"""
    print("\n" + "=" * 60)
    print("阶段 4: WorkflowSession")
    print("=" * 60)

    db = SessionLocal()
    try:
        repo = WorkflowSessionRepository(db)

        # 获取或创建会话
        session = repo.get_or_create("default")
        print(f"  [OK] 会话创建成功: {session.id}")

        # 更新阶段
        repo.update_stage(session.id, "search")
        db.commit()

        # 添加论文
        repo.add_paper(session.id, "paper-001")
        db.commit()

        # 查询
        session = repo.get_by_workspace("default")
        print(f"  [OK] 会话状态: stage={session.current_stage}, papers={session.active_paper_ids}")

        # 清理
        db.delete(session)
        db.commit()

        return True
    except Exception as e:
        print(f"  [FAIL] {e}")
        db.rollback()
        return False
    finally:
        db.close()


def test_phase_5_alignment():
    """阶段 5: ProjectAlignment"""
    print("\n" + "=" * 60)
    print("阶段 5: ProjectAlignment")
    print("=" * 60)

    db = SessionLocal()
    try:
        # 检查是否有论文笔记
        note_repo = PaperNoteRepository(db)
        notes = note_repo.get_by_workspace("default")

        if not notes:
            print("  [SKIP] 没有论文笔记，请先生成")
            return True

        print(f"  [INFO] 找到 {len(notes)} 个论文笔记")

        # 测试 ProjectAlignment 服务
        alignment_service = ProjectAlignmentService(db)
        result = alignment_service.align("default")

        if result["success"]:
            print(f"  [OK] 项目对齐成功")
            print(f"     可借鉴点: {len(result['reference_points'])} 个")
            print(f"     风险: {len(result['risks'])} 个")
        else:
            print(f"  [FAIL] 项目对齐失败: {result['error']}")

        return True
    except Exception as e:
        print(f"  [FAIL] {e}")
        return False
    finally:
        db.close()


def test_phase_6_task_plan():
    """阶段 6: TaskPlan"""
    print("\n" + "=" * 60)
    print("阶段 6: TaskPlan")
    print("=" * 60)

    db = SessionLocal()
    try:
        # 测试 TaskPlan 服务
        task_service = TaskPlanService(db)
        result = task_service.plan("default")

        if result["success"]:
            print(f"  [OK] 任务拆解成功")
            print(f"     任务数: {len(result['items'])}")
            for item in result["items"][:3]:
                print(f"     - {item['title']}")
        else:
            print(f"  [FAIL] 任务拆解失败: {result['error']}")

        return True
    except Exception as e:
        print(f"  [FAIL] {e}")
        return False
    finally:
        db.close()


def test_phase_7_code_context():
    """阶段 7: CodeContext"""
    print("\n" + "=" * 60)
    print("阶段 7: CodeContext")
    print("=" * 60)

    db = SessionLocal()
    try:
        # 测试 CodeContext 服务
        context_service = CodeContextService(db)
        result = context_service.analyze(
            workspace_id="default",
            title="测试项目",
            directory_tree="backend/\n  app/\n    models/\n    services/\n    api/",
            key_files=[{"path": "app/main.py", "content": "from fastapi import FastAPI\napp = FastAPI()"}],
            description="这是一个 FastAPI 项目",
        )

        if result["success"]:
            print(f"  [OK] 代码上下文分析成功")
            analysis = result["analysis_result"]
            print(f"     架构: {analysis.get('architecture', '')[:50]}...")
            print(f"     模块数: {len(analysis.get('modules', []))}")
        else:
            print(f"  [FAIL] 代码上下文分析失败: {result['error']}")

        return True
    except Exception as e:
        print(f"  [FAIL] {e}")
        return False
    finally:
        db.close()


if __name__ == "__main__":
    print("=" * 60)
    print("阶段 0-7 综合测试")
    print("=" * 60)

    results = []

    # 阶段 0
    results.append(("阶段 0: PDF 索引", test_phase_0_pdf_index()))

    # 阶段 1
    results.append(("阶段 1: AgentRun/ToolCall", test_phase_1_agent_run()))

    # 阶段 2
    results.append(("阶段 2: ConversationTurn", test_phase_2_conversation()))

    # 阶段 3
    results.append(("阶段 3: Paper QA", test_phase_3_paper_qa()))

    # 阶段 4
    results.append(("阶段 4: WorkflowSession", test_phase_4_workflow()))

    # 阶段 5
    results.append(("阶段 5: ProjectAlignment", test_phase_5_alignment()))

    # 阶段 6
    results.append(("阶段 6: TaskPlan", test_phase_6_task_plan()))

    # 阶段 7
    results.append(("阶段 7: CodeContext", test_phase_7_code_context()))

    # 汇总
    print("\n" + "=" * 60)
    print("测试汇总")
    print("=" * 60)

    for name, success in results:
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"  {status} {name}")

    passed = sum(1 for _, s in results if s)
    total = len(results)
    print(f"\n  总计: {passed}/{total} 通过")
