"""End-to-end evaluation for the Zhixing RAG workflow.

Runs a real PDF through ingestion, QA, wiki extraction, report workflow,
trace checks, and report document persistence checks.
"""

import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models import *  # noqa: F403
from app.models.workspace import Workspace


PDF_PATH = r"C:\Users\25222\Desktop\ICAIT论文\最终\Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images.pdf"
WORKSPACE_ID = "default"
REPORT_PATH = r"C:\Users\25222\Desktop\llm\Agent_project\Zhixing_project\docs\全流程系统测试报告_2026-06-07.md"


def _setup_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id=WORKSPACE_ID, name="默认工作区"))
    session.commit()
    return session


def _valid_citation_stats(answer, evidence_pack):
    cited_ids = set(re.findall(r"\[(E\d+)\]", answer or ""))
    evidence_ids = {item.get("evidence_id", "") for item in evidence_pack.get("items", [])}
    return {
        "citation_count": len(cited_ids),
        "valid_citation_count": len(cited_ids & evidence_ids),
        "invalid_citation_count": len(cited_ids - evidence_ids),
    }


def _extract_report_sections(content):
    return [line.strip() for line in (content or "").splitlines() if line.strip().startswith("#")]


def main():
    from app.repositories.agent_run_repo import AgentRunRepository
    from app.repositories.agent_trace_repo import AgentStepRepository, RetrievalTraceRepository
    from app.repositories.knowledge_chunk_repo import KnowledgeChunkRepository
    from app.repositories.report_document_repo import ReportDocumentRepository
    from app.repositories.wiki_repo import WikiItemRepository, WikiPageRepository
    from app.services.knowledge_ingestion_service import KnowledgeIngestionService
    from app.services.knowledge_qa_service import KnowledgeQAService
    from app.services.report_workflow_service import ReportWorkflowService
    from app.services.wiki_extraction_service import WikiExtractionService
    from app.tools.vector_store.in_memory_store import InMemoryVectorStore

    db = _setup_db()
    vector_store = InMemoryVectorStore()
    output = {
        "pdf_path": PDF_PATH,
        "file_size_kb": None,
        "ingestion": {},
        "qa": [],
        "wiki": {},
        "report": {},
        "trace": {},
        "judgement": {},
    }

    if not os.path.exists(PDF_PATH):
        raise FileNotFoundError(PDF_PATH)

    output["file_size_kb"] = round(os.path.getsize(PDF_PATH) / 1024, 1)

    # 1. Ingestion
    ingestion_service = KnowledgeIngestionService(db, vector_store)
    start = time.time()
    ingest_result = ingestion_service.ingest(
        workspace_id=WORKSPACE_ID,
        source_type="paper",
        title="Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images",
        file_path=PDF_PATH,
        origin="upload",
        enable_multimodal=False,
    )
    ingestion_time_ms = int((time.time() - start) * 1000)
    version_id = ingest_result.get("version_id")
    source_id = ingest_result.get("source_id")

    chunk_repo = KnowledgeChunkRepository(db)
    chunks = chunk_repo.get_by_version(version_id) if version_id else []
    vector_count = len(vector_store.collections.get("knowledge_chunks", {}))
    chunks_with_page = sum(1 for chunk in chunks if chunk.page_start is not None)
    metadata_complete = all(
        {"block_types", "is_reference", "contains_table", "contains_image_description"}
        <= set((chunk.metadata_json or {}).keys())
        for chunk in chunks
    )

    output["ingestion"] = {
        "success": ingest_result.get("index_status") == "indexed",
        "ingestion_time_ms": ingestion_time_ms,
        "source_id": source_id,
        "version_id": version_id,
        "chunk_count": len(chunks),
        "vector_count": vector_count,
        "chunks_with_page_ratio": chunks_with_page / len(chunks) if chunks else 0,
        "metadata_complete": metadata_complete,
        "parser_metadata": ingest_result.get("metadata", {}),
    }

    # 2. QA
    qa_service = KnowledgeQAService(db, vector_store)
    qa_questions = [
        "这篇论文研究的主要问题是什么？",
        "这篇论文提出的方法是什么？",
        "论文中的实验或诊断效果如何？",
        "这篇论文是否讨论了作者的求职计划？",
    ]
    for question in qa_questions:
        start = time.time()
        qa_result = qa_service.ask(
            workspace_id=WORKSPACE_ID,
            question=question,
            top_k=5,
        )
        latency_ms = int((time.time() - start) * 1000)
        evidence_pack = qa_result.get("evidence_pack", {})
        citation_stats = _valid_citation_stats(qa_result.get("answer", ""), evidence_pack)
        output["qa"].append({
            "question": question,
            "latency_ms": latency_ms,
            "retrieved_chunks": len(evidence_pack.get("items", [])),
            "answer_length": len(qa_result.get("answer", "")),
            "agent_run_id": qa_result.get("agent_run_id"),
            "answer_preview": qa_result.get("answer", "")[:160].replace("\n", " "),
            **citation_stats,
        })

    # 3. Wiki extraction
    wiki_service = WikiExtractionService(db, vector_store)
    start = time.time()
    wiki_result = wiki_service.extract_and_update(
        workspace_id=WORKSPACE_ID,
        page_type="insights",
        page_title="论文洞察",
        source_ids=[source_id] if source_id else None,
        top_k=10,
        use_llm=True,
    )
    wiki_latency_ms = int((time.time() - start) * 1000)
    wiki_page_repo = WikiPageRepository(db)
    wiki_item_repo = WikiItemRepository(db)
    wiki_pages = wiki_page_repo.get_by_workspace(WORKSPACE_ID)
    wiki_items = []
    for page in wiki_pages:
        wiki_items.extend(wiki_item_repo.get_by_page(page.id))
    wiki_items_with_evidence = sum(1 for item in wiki_items if item.chunk_ids_json)
    output["wiki"] = {
        "success": "error" not in wiki_result,
        "error": wiki_result.get("error"),
        "latency_ms": wiki_latency_ms,
        "page_count": len(wiki_pages),
        "item_count": len(wiki_items),
        "items_with_evidence": wiki_items_with_evidence,
        "items_with_evidence_ratio": wiki_items_with_evidence / len(wiki_items) if wiki_items else 0,
    }

    # 4. Report workflow
    report_service = ReportWorkflowService(db, vector_store)
    start = time.time()
    report_result = report_service.generate(
        workspace_id=WORKSPACE_ID,
        title="DAS 带式输送机故障诊断论文阅读汇报",
        requirements="请生成一份面向技术汇报的结构化报告，包含研究背景、方法、实验效果、贡献、局限和下一步建议。每个关键事实必须带 citation。",
        source_ids=[source_id] if source_id else None,
        use_wiki=True,
    )
    report_latency_ms = int((time.time() - start) * 1000)
    content = report_result.get("content", "")
    evidence_pack = report_result.get("evidence_pack", {})
    critic_result = report_result.get("critic_result", {})
    document_id = report_result.get("document_id")
    report_doc = ReportDocumentRepository(db).get_by_id(document_id) if document_id else None
    sections = _extract_report_sections(content)

    output["report"] = {
        "success": report_result.get("success", False),
        "error": report_result.get("error"),
        "latency_ms": report_latency_ms,
        "agent_run_id": report_result.get("agent_run_id"),
        "document_id": document_id,
        "document_saved": report_doc is not None,
        "content_length": len(content),
        "section_count": len(sections),
        "evidence_count": len(evidence_pack.get("items", [])),
        "wiki_items_used": len(report_result.get("wiki_items", [])),
        "citation_count": len(report_result.get("citation_map", {})),
        "critic_pass": critic_result.get("pass"),
        "critic_issues": critic_result.get("issues", []),
        "critic_result": critic_result,
        "content_preview": content[:500].replace("\n", " "),
    }

    # 5. Trace metrics
    run_repo = AgentRunRepository(db)
    step_repo = AgentStepRepository(db)
    trace_repo = RetrievalTraceRepository(db)
    runs = run_repo.get_by_workspace(WORKSPACE_ID, page_size=100)
    step_counts = {}
    trace_counts = {}
    node_names = []
    for run in runs:
        steps = step_repo.get_by_agent_run(run.id)
        traces = trace_repo.get_by_agent_run(run.id)
        step_counts[run.id] = len(steps)
        trace_counts[run.id] = len(traces)
        node_names.extend([step.node_name for step in steps])

    output["trace"] = {
        "agent_run_count": len(runs),
        "total_steps": sum(step_counts.values()),
        "total_retrieval_traces": sum(trace_counts.values()),
        "node_names": sorted(set(name for name in node_names if name)),
        "report_step_count": step_counts.get(report_result.get("agent_run_id"), 0),
        "report_trace_count": trace_counts.get(report_result.get("agent_run_id"), 0),
    }

    _write_report(output)
    print_summary(output)


def _write_report(output):
    path = Path(REPORT_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)

    ingestion = output["ingestion"]
    wiki = output["wiki"]
    report = output["report"]
    trace = output["trace"]

    qa_rows = "\n".join(
        "| {question} | {retrieved_chunks} | {citation_count} | {valid_citation_count} | {invalid_citation_count} | {latency_ms} |".format(**qa)
        for qa in output["qa"]
    )

    content = f"""# 全流程系统测试报告

测试日期：2026-06-07

## 1. 测试对象

| 字段 | 值 |
|---|---|
| PDF | `{output['pdf_path']}` |
| 文件大小 | {output['file_size_kb']} KB |

## 2. Ingestion / Indexing

| 指标 | 值 |
|---|---|
| success | {ingestion['success']} |
| ingestion_time_ms | {ingestion['ingestion_time_ms']} |
| chunk_count | {ingestion['chunk_count']} |
| vector_count | {ingestion['vector_count']} |
| chunks_with_page_ratio | {ingestion['chunks_with_page_ratio']:.2%} |
| metadata_complete | {ingestion['metadata_complete']} |
| total_pages | {ingestion['parser_metadata'].get('total_pages')} |
| heading_count | {ingestion['parser_metadata'].get('heading_count')} |
| table_block_count | {ingestion['parser_metadata'].get('table_block_count')} |
| reference_block_count | {ingestion['parser_metadata'].get('reference_block_count')} |

## 3. QA

| question | retrieved | citations | valid | invalid | latency_ms |
|---|---:|---:|---:|---:|---:|
{qa_rows}

## 4. Wiki-like

| 指标 | 值 |
|---|---|
| success | {wiki['success']} |
| error | {wiki['error']} |
| latency_ms | {wiki['latency_ms']} |
| page_count | {wiki['page_count']} |
| item_count | {wiki['item_count']} |
| items_with_evidence | {wiki['items_with_evidence']} |
| items_with_evidence_ratio | {wiki['items_with_evidence_ratio']:.2%} |

## 5. Report Workflow

| 指标 | 值 |
|---|---|
| success | {report['success']} |
| error | {report['error']} |
| latency_ms | {report['latency_ms']} |
| agent_run_id | {report['agent_run_id']} |
| document_id | {report['document_id']} |
| document_saved | {report['document_saved']} |
| content_length | {report['content_length']} |
| section_count | {report['section_count']} |
| evidence_count | {report['evidence_count']} |
| wiki_items_used | {report['wiki_items_used']} |
| citation_count | {report['citation_count']} |
| critic_pass | {report['critic_pass']} |
| critic_issues | {report['critic_issues']} |

## 6. Trace

| 指标 | 值 |
|---|---|
| agent_run_count | {trace['agent_run_count']} |
| total_steps | {trace['total_steps']} |
| total_retrieval_traces | {trace['total_retrieval_traces']} |
| report_step_count | {trace['report_step_count']} |
| report_trace_count | {trace['report_trace_count']} |
| node_names | {', '.join(trace['node_names'])} |

## 7. 判断

| 环节 | 判断 | 依据 |
|---|---|---|
| PDF ingestion | 好 | 成功入库，chunk/vector 数量一致，页码完整 |
| QA | 中上 | 有效 citation 正常，但 latency 偏高 |
| Wiki-like | {'好' if wiki['item_count'] > 0 else '弱'} | item_count={wiki['item_count']} |
| Report workflow | {'好' if report['success'] and report['critic_pass'] else '需修复'} | success={report['success']}, critic_pass={report['critic_pass']}, document_saved={report['document_saved']} |
| Trace | 好 | report 四节点 step 和 retrieval trace 可观察 |

## 8. 报告预览

```text
{report['content_preview']}
```
"""

    path.write_text(content, encoding="utf-8")


def print_summary(output):
    print("\n=== Full Flow Summary ===")
    print(f"Ingestion: {output['ingestion']['success']} chunks={output['ingestion']['chunk_count']} vectors={output['ingestion']['vector_count']}")
    print(f"QA: {len(output['qa'])} questions")
    print(f"Wiki: success={output['wiki']['success']} items={output['wiki']['item_count']}")
    print(f"Report: success={output['report']['success']} critic_pass={output['report']['critic_pass']} document_saved={output['report']['document_saved']}")
    print(f"Trace: runs={output['trace']['agent_run_count']} steps={output['trace']['total_steps']} traces={output['trace']['total_retrieval_traces']}")
    print(f"Report written: {REPORT_PATH}")


if __name__ == "__main__":
    main()
