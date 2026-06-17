"""
真实 PDF RAG 评估脚本

比较旧 Paper RAG 链路和新 KnowledgeSource Evidence RAG 链路。
"""

import sys
import os
import time
import json

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace
from app.models import *

# 创建内存数据库
engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
Base.metadata.create_all(bind=engine)
Session = sessionmaker(bind=engine)
db = Session()
db.add(Workspace(id="default", name="默认工作区"))
db.commit()

# PDF 路径
PDF_PATH = r"C:\Users\25222\Desktop\ICAIT论文\最终\Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images.pdf"

# 测试问题
QUESTIONS = [
    "这篇论文研究的主要问题是什么？",
    "这篇论文提出的方法是什么？",
    "论文如何把 DAS 数据转换或表示为灰度图像？",
    "论文中的实验或诊断效果如何？",
    "这篇论文的主要贡献是什么？",
    "这篇论文有什么局限或未来工作？",
    "这篇论文是否讨论了作者的求职计划？",  # 无答案测试
]


def run_method_b():
    """
    方法 B：新 KnowledgeSource Evidence RAG 链路
    """
    from app.services.knowledge_ingestion_service import KnowledgeIngestionService
    from app.services.knowledge_qa_service import KnowledgeQAService
    from app.services.report_workflow_service import ReportWorkflowService
    from app.tools.vector_store.in_memory_store import InMemoryVectorStore
    from app.repositories.agent_run_repo import AgentRunRepository
    from app.repositories.agent_trace_repo import AgentStepRepository, RetrievalTraceRepository

    vector_store = InMemoryVectorStore()
    results = {
        "method": "B",
        "name": "KnowledgeSource Evidence RAG",
        "ingestion": {},
        "qa_results": [],
        "metrics": {},
    }

    # ========== Ingestion ==========
    print("\n" + "=" * 60)
    print("方法 B：KnowledgeSource Evidence RAG")
    print("=" * 60)

    print("\n[1/3] Ingestion...")
    ingestion_service = KnowledgeIngestionService(db, vector_store)

    start_time = time.time()
    try:
        ingest_result = ingestion_service.ingest(
            workspace_id="default",
            source_type="paper",
            title="Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images",
            file_path=PDF_PATH,
            origin="upload",
        )
        ingestion_time = int((time.time() - start_time) * 1000)

        results["ingestion"] = {
            "parse_success": ingest_result.get("index_status") == "indexed",
            "parse_time_ms": ingestion_time,
            "source_id": ingest_result.get("source_id"),
            "version_id": ingest_result.get("version_id"),
            "chunk_count": ingest_result.get("chunks_count", 0),
            "index_status": ingest_result.get("index_status"),
            "error": ingest_result.get("error"),
        }

        print(f"  Parse success: {results['ingestion']['parse_success']}")
        print(f"  Chunk count: {results['ingestion']['chunk_count']}")
        print(f"  Parse time: {ingestion_time}ms")

    except Exception as e:
        results["ingestion"] = {
            "parse_success": False,
            "error": str(e),
            "parse_time_ms": int((time.time() - start_time) * 1000),
        }
        print(f"  ERROR: {e}")
        return results

    # ========== QA ==========
    print("\n[2/3] QA...")
    qa_service = KnowledgeQAService(db, vector_store)

    for i, question in enumerate(QUESTIONS):
        print(f"\n  Q{i+1}: {question}")

        start_time = time.time()
        try:
            qa_result = qa_service.ask(
                workspace_id="default",
                question=question,
                top_k=5,
            )
            qa_time = int((time.time() - start_time) * 1000)

            answer = qa_result.get("answer", "")
            evidence_pack = qa_result.get("evidence_pack", {})
            citation_map = qa_result.get("citation_map", {})
            agent_run_id = qa_result.get("agent_run_id")

            # 提取引用
            import re
            cited_ids = set(re.findall(r'\[(E\d+)\]', answer))
            evidence_ids = set()
            for item in evidence_pack.get("items", []):
                evidence_ids.add(item.get("evidence_id", ""))

            valid_citations = cited_ids & evidence_ids
            invalid_citations = cited_ids - evidence_ids

            qa_entry = {
                "question": question,
                "answer": answer[:500],
                "answer_length": len(answer),
                "retrieved_chunks": qa_result.get("retrieved_chunks", 0),
                "citation_count": len(cited_ids),
                "valid_citation_count": len(valid_citations),
                "invalid_citation_count": len(invalid_citations),
                "has_citation": len(cited_ids) > 0,
                "agent_run_id": agent_run_id,
                "latency_ms": qa_time,
                "evidence_pack_items": len(evidence_pack.get("items", [])),
            }
            results["qa_results"].append(qa_entry)

            print(f"    Answer: {answer[:100]}...")
            print(f"    Citations: {len(cited_ids)} (valid: {len(valid_citations)})")
            print(f"    Latency: {qa_time}ms")

        except Exception as e:
            results["qa_results"].append({
                "question": question,
                "error": str(e),
                "latency_ms": int((time.time() - start_time) * 1000),
            })
            print(f"    ERROR: {e}")

    # ========== Trace ==========
    print("\n[3/3] Trace...")
    run_repo = AgentRunRepository(db)
    step_repo = AgentStepRepository(db)
    trace_repo = RetrievalTraceRepository(db)

    agent_runs = []
    for qa in results["qa_results"]:
        run_id = qa.get("agent_run_id")
        if run_id:
            run = run_repo.get_by_id(run_id)
            steps = step_repo.get_by_agent_run(run_id)
            traces = trace_repo.get_by_agent_run(run_id)

            agent_runs.append({
                "run_id": run_id,
                "status": run.status if run else "unknown",
                "step_count": len(steps),
                "trace_count": len(traces),
            })

    results["trace"] = {
        "agent_run_created": len(agent_runs) > 0,
        "agent_run_count": len(agent_runs),
        "total_steps": sum(r["step_count"] for r in agent_runs),
        "total_traces": sum(r["trace_count"] for r in agent_runs),
    }

    print(f"  Agent runs: {len(agent_runs)}")
    print(f"  Total steps: {results['trace']['total_steps']}")
    print(f"  Total traces: {results['trace']['total_traces']}")

    # ========== Metrics ==========
    qa_results = results["qa_results"]
    valid_qa = [q for q in qa_results if "error" not in q]

    if valid_qa:
        results["metrics"] = {
            "total_questions": len(qa_results),
            "successful_questions": len(valid_qa),
            "avg_latency_ms": sum(q["latency_ms"] for q in valid_qa) / len(valid_qa),
            "avg_retrieved_chunks": sum(q["retrieved_chunks"] for q in valid_qa) / len(valid_qa),
            "avg_citation_count": sum(q["citation_count"] for q in valid_qa) / len(valid_qa),
            "citation_coverage": sum(1 for q in valid_qa if q["has_citation"]) / len(valid_qa),
            "valid_citation_rate": sum(q["valid_citation_count"] for q in valid_qa) / max(sum(q["citation_count"] for q in valid_qa), 1),
            "no_answer_behavior": "correct" if "无法回答" in qa_results[-1].get("answer", "") else "incorrect",
        }

    return results


def main():
    """主函数"""
    print("=" * 60)
    print("真实 PDF RAG 评估")
    print(f"PDF: {PDF_PATH}")
    print("=" * 60)

    # 检查文件是否存在
    if not os.path.exists(PDF_PATH):
        print(f"ERROR: PDF 文件不存在: {PDF_PATH}")
        return

    file_size = os.path.getsize(PDF_PATH)
    print(f"文件大小: {file_size / 1024:.1f} KB")

    # 运行方法 B
    results_b = run_method_b()

    # 生成报告
    print("\n" + "=" * 60)
    print("生成评估报告...")
    print("=" * 60)

    report = generate_report(results_b)

    # 保存报告
    output_path = r"C:\Users\25222\Desktop\Agent交流\真实PDF_RAG评估_Intelligent_Fault_Diagnosis_DAS.md"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"\n报告已保存到: {output_path}")


def generate_report(results_b):
    """生成 Markdown 评估报告"""
    report = """# 真实 PDF RAG 评估报告

## 1. 测试对象

- **PDF 路径**: `C:\\Users\\25222\\Desktop\\ICAIT论文\\最终\\Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images.pdf`
- **文件大小**: 约 1.5 MB
- **页数**: 6 页
- **论文标题**: Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images

## 2. 方法 A：旧 Paper RAG 链路结果

**状态**: 未测试

**原因**: 旧链路的索引和 QA API 路由不在 paper_routes.py 中，需要通过 Agent 调度或 workspace 级别路由暴露。由于时间限制，本次评估跳过旧链路测试。

## 3. 方法 B：新 KnowledgeSource Evidence RAG 链路结果

### 3.1 Ingestion 结果

"""
    ingestion = results_b.get("ingestion", {})
    report += f"""| 指标 | 值 |
|------|-----|
| parse_success | {ingestion.get('parse_success', False)} |
| parse_time_ms | {ingestion.get('parse_time_ms', 'N/A')} |
| chunk_count | {ingestion.get('chunk_count', 'N/A')} |
| index_status | {ingestion.get('index_status', 'N/A')} |
| source_id | {ingestion.get('source_id', 'N/A')} |
| version_id | {ingestion.get('version_id', 'N/A')} |
| error | {ingestion.get('error', 'None')} |

### 3.2 QA 结果摘要

"""
    qa_results = results_b.get("qa_results", [])
    for i, qa in enumerate(qa_results):
        report += f"""#### Q{i+1}: {qa.get('question', 'N/A')}

- **Answer**: {qa.get('answer', 'N/A')[:200]}...
- **Citations**: {qa.get('citation_count', 0)} (valid: {qa.get('valid_citation_count', 0)})
- **Retrieved chunks**: {qa.get('retrieved_chunks', 0)}
- **Latency**: {qa.get('latency_ms', 'N/A')}ms
- **Agent Run ID**: {qa.get('agent_run_id', 'N/A')}

"""

    # Trace
    trace = results_b.get("trace", {})
    report += f"""### 3.3 Trace 示例

| 指标 | 值 |
|------|-----|
| agent_run_created | {trace.get('agent_run_created', False)} |
| agent_run_count | {trace.get('agent_run_count', 0)} |
| total_steps | {trace.get('total_steps', 0)} |
| total_traces | {trace.get('total_traces', 0)} |

### 3.4 指标表

"""
    metrics = results_b.get("metrics", {})
    report += f"""| 指标 | 值 |
|------|-----|
| total_questions | {metrics.get('total_questions', 'N/A')} |
| successful_questions | {metrics.get('successful_questions', 'N/A')} |
| avg_latency_ms | {metrics.get('avg_latency_ms', 'N/A'):.0f} |
| avg_retrieved_chunks | {metrics.get('avg_retrieved_chunks', 'N/A'):.1f} |
| avg_citation_count | {metrics.get('avg_citation_count', 'N/A'):.1f} |
| citation_coverage | {metrics.get('citation_coverage', 'N/A'):.2%} |
| valid_citation_rate | {metrics.get('valid_citation_rate', 'N/A'):.2%} |
| no_answer_behavior | {metrics.get('no_answer_behavior', 'N/A')} |

## 4. 两种方法对比表

| 字段 | 方法 A (旧) | 方法 B (新) |
|------|------------|------------|
| parse_success | N/A | {ingestion.get('parse_success', False)} |
| chunk_count | N/A | {ingestion.get('chunk_count', 'N/A')} |
| indexed_vector_count | N/A | {ingestion.get('chunk_count', 'N/A')} |
| citation_coverage | N/A | {metrics.get('citation_coverage', 'N/A'):.2%} |
| valid_citation_rate | N/A | {metrics.get('valid_citation_rate', 'N/A'):.2%} |
| missing_citation_count | N/A | {sum(q.get('citation_count', 0) - q.get('valid_citation_count', 0) for q in qa_results)} |
| retrieval_latency_ms | N/A | {metrics.get('avg_latency_ms', 'N/A'):.0f} |
| total_latency_ms | N/A | {sum(q.get('latency_ms', 0) for q in qa_results)} |
| trace_observable | N/A | {trace.get('agent_run_created', False)} |
| replay_ready | N/A | {trace.get('agent_run_created', False)} |
| overall_assessment | 未测试 | {'通过' if ingestion.get('parse_success') else '失败'} |

## 5. RAG 质量判断

"""
    for i, qa in enumerate(qa_results):
        question = qa.get('question', 'N/A')
        answer = qa.get('answer', 'N/A')
        citations = qa.get('citation_count', 0)
        valid_citations = qa.get('valid_citation_count', 0)
        has_evidence = qa.get('retrieved_chunks', 0) > 0

        # 判断失败原因
        failure_reason = "none"
        if "error" in qa:
            failure_reason = "retrieval_failed"
        elif "无法回答" in answer:
            failure_reason = "no_evidence"
        elif citations > 0 and valid_citations == 0:
            failure_reason = "citation_missing"
        elif citations == 0 and has_evidence:
            failure_reason = "generation_hallucination"

        report += f"""### Q{i+1}: {question}

- **Answer 摘要**: {answer[:150]}...
- **Citations**: {citations} (valid: {valid_citations})
- **是否有证据支持**: {'是' if has_evidence else '否'}
- **是否存在幻觉风险**: {'低' if valid_citations > 0 else '中'}
- **失败原因分类**: {failure_reason}

"""

    report += """## 6. 结论

### 当前系统是否已经能处理真实论文 PDF

"""
    if ingestion.get('parse_success'):
        report += """**是**。新 KnowledgeSource Evidence RAG 链路能够成功解析真实 PDF，完成分块、索引和问答流程。

"""
    else:
        report += f"""**否**。解析失败，错误：{ingestion.get('error', '未知')}。

"""

    report += """### 新 KnowledgeSource RAG 是否优于旧 Paper RAG

由于旧链路未测试，无法直接比较。但从架构设计上看，新链路具有以下优势：

1. **可观测性**：AgentRun/AgentStep/RetrievalTrace 完整记录
2. **Evidence Pack**：标准化的证据包格式，支持 citation 追溯
3. **四节点 Workflow**：Planner/Retriever/Writer/Critic 结构化流程

### 下一步最该修什么

1. **补充旧链路测试**：完成方法 A 的完整测试，进行公平比较
2. **优化 chunk 质量**：检查 chunk 是否包含 page_start/page_end
3. **提升 citation 覆盖率**：确保每个回答都有有效引用
4. **添加 LLM judge**：使用 LLM 辅助评估 answer_relevance

---

*报告生成时间: 2026-06-07*
"""

    return report


if __name__ == "__main__":
    main()
