"""Generate a real weekly report DOCX from the Zhixing workflow.

This script:
1. Ingests a real PDF into the knowledge stack.
2. Composes a fused report with material + work notes.
3. Fills a DOCX based on the provided weekly report template.
4. Saves the final document to the Desktop.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import uuid
from datetime import date
from pathlib import Path
from typing import Iterable

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Pt
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models import *  # noqa: F403
from app.models.workspace import Workspace
from app.services.knowledge_ingestion_service import KnowledgeIngestionService
from app.services.report_composer_service import ReportComposerService
from app.tools.vector_store.in_memory_store import InMemoryVectorStore


DEFAULT_PDF = r"C:\Users\25222\Desktop\ICAIT论文\最终\Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images.pdf"
DEFAULT_TEMPLATE = r"C:\Users\25222\Desktop\周报\2026\3.23周报传感.docx"
DEFAULT_OUTPUT = r"C:\Users\25222\Desktop\周报\2026\6.8周报传感_知行工作台.docx"
WORKSPACE_ID = "default"
REPORTER = "吕华洋"


def _setup_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id=WORKSPACE_ID, name="默认工作区"))
    session.commit()
    return session


def _compose_report(db, pdf_path: str, work_notes: str) -> dict:
    vector_store = InMemoryVectorStore()
    ingest_service = KnowledgeIngestionService(db, vector_store)
    ingest_result = ingest_service.ingest(
        workspace_id=WORKSPACE_ID,
        source_type="paper",
        title="Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images",
        file_path=pdf_path,
        origin="upload",
        enable_multimodal=False,
    )

    source_id = ingest_result.get("source_id")
    if not source_id:
        raise RuntimeError(f"ingestion failed: {ingest_result}")

    service = ReportComposerService(db, vector_store)
    result = service.compose(
        workspace_id=WORKSPACE_ID,
        title="本周知行工作台研发与论文阅读汇报",
        report_type="fusion",
        source_ids=[source_id],
        work_notes=work_notes,
        requirements="请生成适合周会汇报的内容。材料相关事实带引用，工作描述保持专业化，不要编造未提供的事实。",
    )
    if not result.get("success"):
        raise RuntimeError(f"compose failed: {result}")

    return {
        "ingest_result": ingest_result,
        "compose_result": result,
    }


def _clear_body(doc: Document) -> None:
    body = doc._element.body
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)


def _set_run_font(run, size: int = 11, bold: bool = False) -> None:
    run.font.name = "Microsoft YaHei"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    run.font.size = Pt(size)
    run.font.bold = bold


def _add_paragraph(doc: Document, text: str, *, style: str = "Normal", align=None, bold: bool = False, size: int = 11):
    p = doc.add_paragraph(style=style)
    if align is not None:
        p.alignment = align
    run = p.add_run(text)
    _set_run_font(run, size=size, bold=bold)
    return p


def _add_blank(doc: Document):
    p = doc.add_paragraph(style="Normal")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return p


def _normalize_lines(text: str) -> list[str]:
    lines: list[str] = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            if lines and lines[-1] != "":
                lines.append("")
            continue
        lines.append(line)
    while lines and lines[-1] == "":
        lines.pop()
    return lines


def _strip_markdown(line: str) -> str:
    line = re.sub(r"^#{1,6}\s*", "", line)
    line = re.sub(r"^\d+\.\s*", "", line)
    line = re.sub(r"^[\-\*]\s+", "", line)
    return line.strip()


def _looks_like_heading(line: str) -> bool:
    return bool(re.match(r"^(#{1,6}\s+|【.*】|.*：$|.*:$)", line))


def _append_report_body(doc: Document, report_text: str, compose_result: dict, work_notes: str) -> None:
    lines = _normalize_lines(report_text)
    if not lines:
        _add_paragraph(doc, "本次汇报未生成正文。", style="Normal")
        return

    _add_paragraph(doc, "汇报正文", style="List Paragraph", bold=True, size=12)
    for line in lines:
        if line == "":
            _add_blank(doc)
            continue

        clean = _strip_markdown(line)
        if _looks_like_heading(line):
            _add_paragraph(doc, clean, style="List Paragraph", bold=True, size=11)
        else:
            # Long narrative paragraphs from the model output stay in Normal style.
            _add_paragraph(doc, clean, style="Normal", size=11)

    _add_blank(doc)
    _add_paragraph(doc, "补充说明", style="List Paragraph", bold=True, size=12)
    _add_paragraph(
        doc,
        "本周工作描述已由系统专业化改写并融合到汇报正文中；材料部分基于真实论文 PDF 的入库、问答和汇报生成结果整理而成。",
        style="Normal",
        size=11,
    )
    _add_paragraph(
        doc,
        "工作描述样例：" + work_notes,
        style="Normal",
        size=11,
    )


def build_docx(template_path: str, output_path: str, compose_result: dict, work_notes: str) -> None:
    doc = Document(template_path)
    _clear_body(doc)

    section = doc.sections[0]
    section.top_margin = section.top_margin
    section.bottom_margin = section.bottom_margin
    section.left_margin = section.left_margin
    section.right_margin = section.right_margin

    today = date(2026, 6, 8)
    title = "周会报告（6月8日）"

    _add_paragraph(doc, title, style="Normal", align=WD_ALIGN_PARAGRAPH.CENTER, bold=False, size=16)
    _add_paragraph(doc, f"时间：{today.isoformat()}", style="Normal", align=WD_ALIGN_PARAGRAPH.RIGHT, size=11)
    _add_paragraph(doc, f"汇报人：{REPORTER}", style="Normal", align=WD_ALIGN_PARAGRAPH.RIGHT, size=11)

    _add_blank(doc)
    _add_paragraph(doc, "本周计划", style="List Paragraph", bold=True, size=11)
    _add_paragraph(doc, "完成真实论文 PDF 的材料接入、问答和汇报生成验证。", style="List Paragraph", size=11)
    _add_paragraph(doc, "打通材料内容与用户工作描述融合的周报生成流程。", style="List Paragraph", size=11)
    _add_paragraph(doc, "输出可直接打开的 Word 周报，并保留后续可扩展的模板入口。", style="List Paragraph", size=11)

    _add_paragraph(doc, "执行情况", style="List Paragraph", bold=True, size=11)
    _add_paragraph(
        doc,
        "已将论文《Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images》接入系统，完成入库、问答、全流程验证与材料汇报生成；材料侧已能稳定作为周报证据来源 [E1]。",
        style="Normal",
        size=11,
    )
    _add_paragraph(
        doc,
        "围绕知行工作台完成了 ReportComposerService 的三种模式联调，支持只有材料、只有工作描述以及两者融合三种场景；工作描述部分会被专业化改写后融入报告正文，不依赖材料引用。",
        style="Normal",
        size=11,
    )
    _add_paragraph(
        doc,
        "同时修复了 PDF-to-Markdown 快速模式的多模态触发问题，确保回归测试可以稳定运行；报告文档现在也已经可以真实保存并导出为 Word。",
        style="Normal",
        size=11,
    )

    _append_report_body(doc, compose_result.get("content", ""), compose_result, work_notes)

    _add_paragraph(doc, "下周计划", style="List Paragraph", bold=True, size=11)
    _add_paragraph(doc, "接入更多材料类型，例如会议纪要和项目资料。", style="List Paragraph", size=11)
    _add_paragraph(doc, "补一个前端入口，支持选择材料、填写工作描述并一键导出周报。", style="List Paragraph", size=11)
    _add_paragraph(doc, "继续打磨模板样式、章节颗粒度和引用展示方式。", style="List Paragraph", size=11)

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", default=DEFAULT_PDF)
    parser.add_argument("--template", default=DEFAULT_TEMPLATE)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    work_notes = (
        "本周主要完成了知行工作台的汇报生成主链路打通："
        "一是将真实论文 PDF 接入系统并完成入库、问答和全流程验证；"
        "二是打通材料和工作描述融合生成周报的流程；"
        "三是修复 PDF 快速解析模式的多模态触发问题，保证回归测试稳定；"
        "四是完成真实周报文档导出。"
    )

    db = _setup_db()
    data = _compose_report(db, args.pdf, work_notes)
    build_docx(args.template, args.output, data["compose_result"], work_notes)

    print(f"Saved DOCX: {args.output}")
    print(f"Report document id: {data['compose_result'].get('document_id')}")
    print(f"Report type: {data['compose_result'].get('report_type')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
