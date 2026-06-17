"""
中文 Docx RAG Hybrid 对比

使用中文周报 docx → Chinese queries → BM25 完全激活 → 对比 dense vs hybrid+rerank。
"""

import sys, os, time, json, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.base import Base
from app.models.workspace import Workspace
from app.models import *
from app.services.knowledge_ingestion_service import KnowledgeIngestionService
from app.services.knowledge_retrieval_service import KnowledgeRetrievalService
from app.services.eval_metric_service import EvalMetricService
from app.services.knowledge_chunking_service import knowledge_chunking_service
from app.tools.vector_store.in_memory_store import InMemoryVectorStore
from app.repositories.knowledge_chunk_repo import KnowledgeChunkRepository
from app.services.golden_set_service import resolve_golden_set

DOCX_PATH = r"C:\Users\25222\Desktop\周报\2026\6.1周报传感.docx"

# 中文周报较短（~2400字符），用小 chunk_size 产生更多 chunks 以便评估
from app.core.config import settings
settings.MAX_CHARS_PER_CHUNK = 800   # 临时降低
settings.CHUNK_OVERLAP_CHARS = 150

engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
Base.metadata.create_all(bind=engine)
Session = sessionmaker(bind=engine)
db = Session()
db.add(Workspace(id="default", name="默认工作区"))
db.commit()


def build_golden_set(chunks_list):
    """为中文周报构建简单 golden set：基于内容关键词半自动标注。"""
    cases = [
        {"case_id": "q1_overview", "question": "本周工作的总体情况是什么？完成了哪些主要任务？", "keywords": ["本周", "完成", "工作", "进展", "情况"]},
        {"case_id": "q2_das", "question": "DAS 传感相关的实验或进展有哪些？", "keywords": ["DAS", "传感", "光纤", "信号", "采集"]},
        {"case_id": "q3_model", "question": "模型训练或算法方面做了什么？", "keywords": ["模型", "训练", "算法", "网络", "CNN", "学习"]},
        {"case_id": "q4_data", "question": "数据处理方面有哪些工作？", "keywords": ["数据", "预处理", "标注", "清洗", "集"]},
        {"case_id": "q5_issue", "question": "遇到了什么困难或风险？", "keywords": ["问题", "困难", "风险", "瓶颈", "不足"]},
        {"case_id": "q6_plan", "question": "下周计划是什么？", "keywords": ["下周", "计划", "安排", "后续", "目标"]},
        {"case_id": "q7_no_answer", "question": "这篇周报是否涉及财务报销流程？", "keywords": [], "no_answer": True},
    ]

    # 关键词匹配标注
    for case in cases:
        if case.get("no_answer"):
            case["relevant_chunk_ids"] = []
            continue
        kw_list = case.get("keywords", [])
        relevant = []
        for i, chunk in enumerate(chunks_list):
            text_lower = (chunk.get("text", "") + " " + (chunk.get("section_title") or "")).lower()
            hits = sum(1 for kw in kw_list if kw.lower() in text_lower)
            if hits >= 2:
                relevant.append(chunk.get("chunk_id", ""))
        case["relevant_chunk_ids"] = relevant

    return cases


def run():
    vector_store = InMemoryVectorStore()

    print("=" * 70)
    print("  中文 Docx Hybrid vs Dense-only 对比")
    print("=" * 70)

    # ===== 1. Ingestion =====
    print("\n[1/3] Ingesting Chinese docx...")
    svc = KnowledgeIngestionService(db, vector_store)
    start = time.time()
    result = svc.ingest(
        workspace_id="default",
        source_type="project_doc",
        title="6.1周报传感",
        file_path=DOCX_PATH,
        origin="upload",
        enable_multimodal=False,
    )
    ingest_ms = int((time.time() - start) * 1000)
    version_id = result.get("version_id")
    source_id = result.get("source_id")

    chunk_repo = KnowledgeChunkRepository(db)
    chunks = chunk_repo.get_by_version(version_id) if version_id else []
    chunks_list = [{
        "chunk_id": c.id, "chunk_index": c.chunk_index,
        "section_title": c.section_title or "", "page_start": c.page_start,
        "page_end": c.page_end, "text": c.text,
        "is_reference": (c.metadata_json or {}).get("is_reference", False),
        "is_table": (c.metadata_json or {}).get("contains_table", False),
    } for c in chunks]

    # Chunk quality
    report = knowledge_chunking_service.chunk_quality_report(chunks_list)
    print(f"  Ingestion: {ingest_ms}ms")
    print(f"  Chunks: {report['chunk_count']}, avg={report['avg_chunk_chars']}chars, "
          f"max={report['max_chunk_chars']}, oversize={report['chunks_over_size_count']}")
    print(f"  References: {report['reference_chunk_count']}, Tables: {report['table_chunk_count']}")

    # ===== 2. Golden set =====
    print("\n[2/3] Building golden set...")
    golden = build_golden_set(chunks_list)
    relevant_counts = [len(c.get("relevant_chunk_ids", [])) for c in golden if not c.get("no_answer")]
    print(f"  Cases: {len(golden)}, relevant range: {min(relevant_counts)}-{max(relevant_counts)}")

    # ===== 3. Compare =====
    print(f"\n[3/3] Running comparison ({len(golden)} Chinese queries)...\n")

    dense_svc = KnowledgeRetrievalService(vector_store, db)

    results = []
    for case in golden:
        cid = case["case_id"]
        question = case["question"]
        relevant_ids = set(case.get("relevant_chunk_ids", []))

        # Dense-only
        t0 = time.time()
        dpack = dense_svc.retrieve(query=question, workspace_id="default",
                                   source_ids=[source_id] if source_id else None,
                                   top_k=10, use_hybrid=False)
        dms = int((time.time() - t0) * 1000)
        dids = [item.get("chunk_id", "") for item in dpack.get("items", [])]

        # Hybrid
        t0 = time.time()
        hpack = dense_svc.retrieve(query=question, workspace_id="default",
                                   source_ids=[source_id] if source_id else None,
                                   top_k=5, use_hybrid=True)
        hms = int((time.time() - t0) * 1000)
        hids = [item.get("chunk_id", "") for item in hpack.get("items", [])]
        hmeta = hpack.get("pipeline_meta", {})

        if case.get("no_answer"):
            dr5 = dr10 = dm = hr5 = hr10 = hm = None
        else:
            dr5 = EvalMetricService.recall_at_k(dids, relevant_ids, k=5)
            dr10 = EvalMetricService.recall_at_k(dids, relevant_ids, k=10)
            dm = EvalMetricService.mrr(dids, relevant_ids)
            hr5 = EvalMetricService.recall_at_k(hids, relevant_ids, k=5)
            hr10 = EvalMetricService.recall_at_k(hids, relevant_ids, k=10)
            hm = EvalMetricService.mrr(hids, relevant_ids)

        fstat = hmeta.get("fusion_stats", {})
        def _fmt(v): return f"{v:.2f}" if v is not None else "N/A"
        print(f"  {cid:20s}  rel={len(relevant_ids):3d}  "
              f"dense@5={_fmt(dr5)}  hyb@5={_fmt(hr5)}  "
              f"dMRR={_fmt(dm)} hMRR={_fmt(hm)}  "
              f"both={fstat.get('from_both',0)} d_only={fstat.get('dense_only',0)} b_only={fstat.get('bm25_only',0)}")

        results.append({"case_id": cid, "dense_recall5": dr5, "hybrid_recall5": hr5,
                        "dense_mrr": dm, "hybrid_mrr": hm, "dense_ms": dms, "hybrid_ms": hms,
                        "fusion_stats": fstat, "query_type": hmeta.get("query_type"),
                        "cross_lang": hmeta.get("cross_language")})

    # ===== Summary =====
    valid = [r for r in results if r.get("dense_recall5") is not None]
    if valid:
        avg_d5 = sum(r["dense_recall5"] for r in valid) / len(valid)
        avg_h5 = sum(r["hybrid_recall5"] for r in valid) / len(valid)
        avg_dm = sum(r["dense_mrr"] for r in valid) / len(valid)
        avg_hm = sum(r["hybrid_mrr"] for r in valid) / len(valid)
        avg_dms = sum(r["dense_ms"] for r in valid) / len(valid)
        avg_hms = sum(r["hybrid_ms"] for r in valid) / len(valid)
        total_both = sum(r["fusion_stats"].get("from_both", 0) for r in valid)
        total_donly = sum(r["fusion_stats"].get("dense_only", 0) for r in valid)
        total_bonly = sum(r["fusion_stats"].get("bm25_only", 0) for r in valid)

        print(f"\n{'='*70}")
        print(f"  汇总对比 (Chinese docx, {len(chunks_list)} chunks)")
        print(f"{'='*70}")
        print(f"  {'指标':<25} {'Dense-only':>12} {'Hybrid+Rerank':>14} {'变化':>10}")
        print(f"  {'mean_recall@5':<25} {avg_d5:>12.4f} {avg_h5:>14.4f} {avg_h5-avg_d5:>+10.4f}")
        print(f"  {'mean_mrr':<25} {avg_dm:>12.4f} {avg_hm:>14.4f} {avg_hm-avg_dm:>+10.4f}")
        print(f"  {'avg_latency_ms':<25} {avg_dms:>12.0f} {avg_hms:>14.0f} {((avg_hms/avg_dms)-1)*100 if avg_dms else 0:>+9.0f}%")
        print(f"\n  BM25 Fusion: both={total_both}, dense_only={total_donly}, bm25_only={total_bonly}")
        cross = sum(1 for r in valid if r["cross_lang"]) if valid else 0
        print(f"  Cross-language detections: {cross}/{len(valid)}")
        qtypes = set(r["query_type"] for r in valid if r["query_type"])
        print(f"  Query types: {qtypes}")


if __name__ == "__main__":
    run()
