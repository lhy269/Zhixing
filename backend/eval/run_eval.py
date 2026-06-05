"""
知行工作台评测脚本

执行评测任务并生成报告。
"""

import os
import sys
import json
import time
import io
from datetime import datetime

# 设置标准输出编码为 utf-8
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# 添加项目路径
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, backend_dir)

from app.db.session import SessionLocal
from app.services.paper_qa_service import PaperQAService
from app.services.project_alignment_service import ProjectAlignmentService
from app.services.task_plan_service import TaskPlanService
from app.services.code_plan_service import CodePlanService
from app.services.report_document_service import ReportDocumentService
from app.repositories.paper_repo import PaperRepository


def load_tasks():
    """加载评测任务"""
    tasks_file = os.path.join(os.path.dirname(__file__), "tasks.json")
    with open(tasks_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["tasks"]


def get_test_paper_id(db):
    """获取测试论文 ID"""
    paper_repo = PaperRepository(db)
    papers = paper_repo.get_by_workspace("default")
    if papers:
        return papers[0].id
    return None


def run_paper_qa(db, task, paper_id):
    """执行文献问答评测"""
    qa_service = PaperQAService(db)
    result = qa_service.ask(
        paper_id=paper_id,
        question=task["input"]["question"],
        workspace_id="default",
    )
    return result


def run_project_alignment(db, task):
    """执行项目对齐评测"""
    alignment_service = ProjectAlignmentService(db)
    result = alignment_service.align("default")
    return result


def run_task_plan(db, task):
    """执行任务拆解评测"""
    task_service = TaskPlanService(db)
    result = task_service.plan("default")
    return result


def run_code_plan(db, task):
    """执行代码规划评测"""
    plan_service = CodePlanService(db)
    result = plan_service.plan("default")
    return result


def run_report_document(db, task):
    """执行汇报生成评测"""
    report_service = ReportDocumentService(db)
    result = report_service.generate(
        workspace_id="default",
        title=task["input"].get("title", "项目汇报"),
    )
    return result


def evaluate_result(task, result):
    """评估结果"""
    success = result.get("success", False)

    if not success:
        return {
            "passed": False,
            "reason": result.get("error", "Unknown error"),
        }

    # 检查必需字段
    expected_fields = task.get("expected_fields", [])
    for field in expected_fields:
        if field not in result:
            return {
                "passed": False,
                "reason": f"Missing expected field: {field}",
            }
        value = result[field]
        if isinstance(value, (list, dict)) and len(value) == 0:
            return {
                "passed": False,
                "reason": f"Field {field} is empty",
            }

    return {
        "passed": True,
        "reason": "All checks passed",
    }


def run_eval():
    """执行评测"""
    print("=" * 60)
    print("知行工作台评测")
    print("=" * 60)

    # 加载任务
    tasks = load_tasks()
    print(f"\n加载了 {len(tasks)} 个评测任务")

    db = SessionLocal()
    results = []

    try:
        # 获取测试论文 ID
        paper_id = get_test_paper_id(db)
        if not paper_id:
            print("[ERROR] 没有找到测试论文，请先上传并索引论文")
            return

        print(f"使用测试论文: {paper_id}")

        # 执行评测
        for i, task in enumerate(tasks, 1):
            task_id = task["id"]
            task_type = task["type"]
            task_name = task["name"]

            print(f"\n[{i}/{len(tasks)}] {task_name} ({task_id})")

            start_time = time.time()

            try:
                # 根据任务类型执行
                if task_type == "paper_note":
                    print("  [SKIP] PaperNote 需要单独测试")
                    result = {"success": True, "skipped": True}
                elif task_type == "paper_qa":
                    result = run_paper_qa(db, task, paper_id)
                elif task_type == "project_alignment":
                    result = run_project_alignment(db, task)
                elif task_type == "task_plan":
                    result = run_task_plan(db, task)
                elif task_type == "code_plan":
                    result = run_code_plan(db, task)
                elif task_type == "report_document":
                    result = run_report_document(db, task)
                else:
                    result = {"success": False, "error": f"Unknown task type: {task_type}"}

                elapsed = time.time() - start_time

                # 评估结果
                if result.get("skipped"):
                    eval_result = {"passed": True, "reason": "Skipped"}
                else:
                    eval_result = evaluate_result(task, result)

                status = "PASS" if eval_result["passed"] else "FAIL"
                print(f"  [{status}] {eval_result['reason']}")
                print(f"  耗时: {elapsed:.2f}s")

                results.append({
                    "task_id": task_id,
                    "task_type": task_type,
                    "task_name": task_name,
                    "passed": eval_result["passed"],
                    "reason": eval_result["reason"],
                    "elapsed": round(elapsed, 2),
                })

            except Exception as e:
                elapsed = time.time() - start_time
                print(f"  [ERROR] {str(e)}")
                results.append({
                    "task_id": task_id,
                    "task_type": task_type,
                    "task_name": task_name,
                    "passed": False,
                    "reason": str(e),
                    "elapsed": round(elapsed, 2),
                })

    finally:
        db.close()

    # 生成报告
    generate_report(results)

    return results


def generate_report(results):
    """生成评测报告"""
    print("\n" + "=" * 60)
    print("评测报告")
    print("=" * 60)

    # 统计
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    failed = total - passed

    # 按类型统计
    type_stats = {}
    for r in results:
        task_type = r["task_type"]
        if task_type not in type_stats:
            type_stats[task_type] = {"total": 0, "passed": 0}
        type_stats[task_type]["total"] += 1
        if r["passed"]:
            type_stats[task_type]["passed"] += 1

    # 输出结果
    print(f"\n总任务数: {total}")
    print(f"通过: {passed}")
    print(f"失败: {failed}")
    print(f"通过率: {passed/total*100:.1f}%")

    print("\n按类型统计:")
    for task_type, stats in type_stats.items():
        pass_rate = stats["passed"] / stats["total"] * 100 if stats["total"] > 0 else 0
        print(f"  {task_type}: {stats['passed']}/{stats['total']} ({pass_rate:.1f}%)")

    # 输出失败任务
    failed_tasks = [r for r in results if not r["passed"]]
    if failed_tasks:
        print("\n失败任务:")
        for r in failed_tasks:
            print(f"  - {r['task_name']}: {r['reason']}")

    # 保存报告
    report_path = os.path.join(os.path.dirname(__file__), "results", "eval_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# 知行工作台评测报告\n\n")
        f.write(f"**评测时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("## 总体结果\n\n")
        f.write(f"| 指标 | 值 |\n")
        f.write(f"|------|-----|\n")
        f.write(f"| 总任务数 | {total} |\n")
        f.write(f"| 通过 | {passed} |\n")
        f.write(f"| 失败 | {failed} |\n")
        f.write(f"| 通过率 | {passed/total*100:.1f}% |\n\n")

        f.write("## 按类型统计\n\n")
        f.write("| 类型 | 通过/总数 | 通过率 |\n")
        f.write("|------|-----------|--------|\n")
        for task_type, stats in type_stats.items():
            pass_rate = stats["passed"] / stats["total"] * 100 if stats["total"] > 0 else 0
            f.write(f"| {task_type} | {stats['passed']}/{stats['total']} | {pass_rate:.1f}% |\n")

        f.write("\n## 详细结果\n\n")
        f.write("| 任务ID | 类型 | 名称 | 结果 | 原因 |\n")
        f.write("|--------|------|------|------|------|\n")
        for r in results:
            status = "✅" if r["passed"] else "❌"
            f.write(f"| {r['task_id']} | {r['task_type']} | {r['task_name']} | {status} | {r['reason']} |\n")

        if failed_tasks:
            f.write("\n## 失败任务详情\n\n")
            for r in failed_tasks:
                f.write(f"### {r['task_name']}\n")
                f.write(f"- **任务ID**: {r['task_id']}\n")
                f.write(f"- **失败原因**: {r['reason']}\n\n")

    print(f"\n报告已保存到: {report_path}")


if __name__ == "__main__":
    run_eval()
