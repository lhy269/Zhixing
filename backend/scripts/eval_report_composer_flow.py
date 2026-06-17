"""Evaluate ReportComposerService with real material and work notes.

This script focuses on the MVP business flow:
- material-only report
- work-notes-only report
- fused material + work-notes report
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


WORKSPACE_ID = "default"
PDF_PATH = r"C:\Users\25222\Desktop\ICAIT论文\最终\Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images.pdf"
REPORT_PATH = r"C:\Users\25222\Desktop\llm\Agent_project\Zhixing_project\docs\ReportComposer真实流程评估_2026-06-08.md"

WORK_NOTES = """本周主要做了知行工作台的 RAG 改造：
1. 修复了 PDF 解析后 chunk 没有页码和 metadata 的问题。
2. 增加了 KnowledgeSource、EvidencePack、Wiki 和 Trace 相关链路。
3. 跑通了真实论文 PDF 的入库、问答和报告生成测试。
4. 修复了 ReportDocument 没有真实落库的问题。
5. 补充了多组 pytest 和评估脚本，方便后续复盘。"""


def _setup_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id=WORKSPACE_ID, name="默认工作区"))
    session.commit()
    return session


def _citation_count(content):
    return len(set(re.findall(r"\[(E\d+)\]", content or "")))


def _section_count(content):
    return len([line for line in (content or "").splitlines() if line.strip().startswith("#")])


def _run_case(service, case_name, **kwargs):
    start = time.time()
    result = service.compose(workspace_id=WORKSPACE_ID, **kwargs)
    latency_ms = int((time.time() - start) * 1000)
    content = result.get("content", "")
    critic = result.get("critic_result", {})
    return {
        "case_name": case_name,
        "success": result.get("success", False),
        "report_type": result.get("report_type"),
        "document_saved": result.get("document_saved", False),
        "document_id": result.get("document_id"),
        "agent_run_id": result.get("agent_run_id"),
        "latency_ms": latency_ms,
        "content_length": len(content),
        "section_count": _section_count(content),
        "citation_count_in_text": _citation_count(content),
        "citation_map_count": sum(len(v) for v in result.get("citation_map", {}).values()),
        "evidence_count": len(result.get("evidence_pack", {}).get("items", [])),
        "work_summary_length": len(result.get("work_summary", "")),
        "critic_pass": critic.get("pass"),
        "critic_issues": critic.get("issues", []),
        "content_preview": content[:500].replace("\n", " "),
        "work_summary_preview": result.get("work_summary", "")[:300].replace("\n", " "),
    }


def main():
    from app.repositories.report_document_repo import ReportDocumentRepository
    from app.services.knowledge_ingestion_service import KnowledgeIngestionService
    from app.services.report_composer_service import ReportComposerService
    from app.tools.vector_store.in_memory_store import InMemoryVectorStore

    db = _setup_db()
    vector_store = InMemoryVectorStore()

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
    source_id = ingest_result.get("source_id")

    service = ReportComposerService(db, vector_store)

    cases = [
        _run_case(
            service,
            "material_only",
            title="DAS 带式输送机故障诊断论文阅读汇报",
            report_type="material",
            source_ids=[source_id],
            requirements="请生成一份材料阅读汇报，包含研究背景、方法、实验效果和可借鉴点。",
        ),
        _run_case(
            service,
            "work_notes_only",
            title="本周工作周报",
            report_type="work_notes",
            work_notes=WORK_NOTES,
            requirements="请生成一份专业、适合组会汇报的工作周报。",
        ),
        _run_case(
            service,
            "fusion",
            title="本周知行工作台研发与论文阅读汇报",
            report_type="fusion",
            source_ids=[source_id],
            work_notes=WORK_NOTES,
            requirements="请将论文阅读内容和本周工程进展融合成一份完整汇报。材料事实带引用，个人工作描述不需要引用。",
        ),
    ]

    repo = ReportDocumentRepository(db)
    for case in cases:
        case["document_read_back"] = repo.get_by_id(case["document_id"]) is not None

    _write_report(ingest_result, ingestion_time_ms, cases)
    print("=== ReportComposer Flow Summary ===")
    print(f"Ingestion: {ingest_result.get('index_status')} chunks={ingest_result.get('chunks_count')} latency_ms={ingestion_time_ms}")
    for case in cases:
        print(
            f"{case['case_name']}: success={case['success']} "
            f"saved={case['document_saved']} read_back={case['document_read_back']} "
            f"critic={case['critic_pass']} citations={case['citation_map_count']} "
            f"latency_ms={case['latency_ms']}"
        )
    print(f"Report written: {REPORT_PATH}")


def _write_report(ingest_result, ingestion_time_ms, cases):
    rows = "\n".join(
        "| {case_name} | {success} | {report_type} | {document_saved} | {document_read_back} | {critic_pass} | {content_length} | {section_count} | {citation_map_count} | {evidence_count} | {work_summary_length} | {latency_ms} |".format(**case)
        for case in cases
    )
    previews = "\n\n".join(
        f"### {case['case_name']}\n\n"
        f"- critic_issues: `{case['critic_issues']}`\n"
        f"- work_summary_preview: {case['work_summary_preview'] or 'N/A'}\n\n"
        f"```text\n{case['content_preview']}\n```"
        for case in cases
    )

    content = f"""# ReportComposer 真实流程评估

测试日期：2026-06-08

## 1. 测试对象

| 字段 | 值 |
|---|---|
| PDF | `{PDF_PATH}` |
| work_notes | 使用内置本周研发描述样例 |

## 2. Ingestion

| 指标 | 值 |
|---|---|
| index_status | {ingest_result.get('index_status')} |
| chunks_count | {ingest_result.get('chunks_count')} |
| ingestion_time_ms | {ingestion_time_ms} |
| total_pages | {ingest_result.get('metadata', {}).get('total_pages')} |
| heading_count | {ingest_result.get('metadata', {}).get('heading_count')} |

## 3. 三种模式指标

| case | success | report_type | document_saved | document_read_back | critic_pass | content_length | section_count | citation_map_count | evidence_count | work_summary_length | latency_ms |
|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|
{rows}

## 4. 结果判断

- `material_only`：验证只有材料时是否能生成材料汇报。
- `work_notes_only`：验证没有材料时是否仍能生成工作周报，且不因缺 citation 失败。
- `fusion`：验证材料内容和用户工作描述是否能融合进同一份汇报。
- `document_read_back=True` 表示文档不只是返回了 ID，而是能从数据库读回。

## 5. 内容预览

{previews}
"""

    path = Path(REPORT_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    main()
