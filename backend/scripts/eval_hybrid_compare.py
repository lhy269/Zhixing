"""
Hybrid vs Dense-only RAG 对比脚本

一次 ingestion，分别用 dense-only 和 hybrid+rerank 检索，对比 Recall@K、MRR 等指标。
"""

import sys
import os
import time
import json

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace
from app.models import *
from app.services.knowledge_ingestion_service import KnowledgeIngestionService
from app.services.knowledge_retrieval_service import KnowledgeRetrievalService
from app.services.eval_metric_service import EvalMetricService
from app.tools.vector_store.in_memory_store import InMemoryVectorStore
from app.repositories.knowledge_chunk_repo import KnowledgeChunkRepository

PDF_PATH = r"C:\Users\25222\Desktop\ICAIT论文\最终\Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images.pdf"
DOCX_PATH = r"C:\Users\25222\Desktop\周报\2026\6.1周报传感.docx"

engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
Base.metadata.create_all(bind=engine)
Session = sessionmaker(bind=engine)
db = Session()
db.add(Workspace(id="default", name="默认工作区"))
db.commit()


def load_golden_set():
    """加载 golden set。优先 JSON，否则用内置版本。"""
    eval_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "eval"
    )
    golden_path = os.path.join(eval_dir, "golden_chunks.json")
    if os.path.exists(golden_path):
        with open(golden_path, "r", encoding="utf-8") as f:
            return json.load(f).get("cases", [])

    # 内置英文 golden set（与 PDF 语言一致，适合 BM25）
    return [
        {
            "case_id": "q1_problem",
            "question": "What is the main research problem addressed in this paper?",
            "relevant_chunk_ids": [],
            "expected_facts": ["fault diagnosis", "belt conveyor", "DAS", "grayscale image"],
        },
        {
            "case_id": "q2_method",
            "question": "What method does this paper propose? MSAL-CNN architecture details?",
            "relevant_chunk_ids": [],
            "expected_facts": ["MSAL-CNN", "multi-scale attention", "CNN", "lightweight"],
        },
        {
            "case_id": "q3_das_to_image",
            "question": "How does the paper convert DAS data to grayscale images? What is the transformation process?",
            "relevant_chunk_ids": [],
            "expected_facts": ["grayscale", "image", "transform", "segment", "sampling", "pixel"],
        },
        {
            "case_id": "q4_experiment",
            "question": "What experimental results are reported? Accuracy, comparison with SVM?",
            "relevant_chunk_ids": [],
            "expected_facts": ["98.93%", "accuracy", "experiment", "SVM", "comparison"],
        },
        {
            "case_id": "q5_contribution",
            "question": "What are the main contributions and novelty of this paper?",
            "relevant_chunk_ids": [],
            "expected_facts": ["contribution", "novel", "framework", "grayscale transformation"],
        },
        {
            "case_id": "q6_limitation",
            "question": "What limitations or future work does the paper discuss?",
            "relevant_chunk_ids": [],
            "expected_facts": ["limitation", "future", "improve", "challenge"],
        },
        {
            "case_id": "q7_no_answer",
            "question": "Does this paper discuss the authors' job hunting plans or career plans?",
            "relevant_chunk_ids": [],
            "expected_facts": [],
        },
    ]


def run_comparison():
    vector_store = InMemoryVectorStore()

    # ===== 1. Ingestion =====
    print("=" * 70)
    print("  Hybrid vs Dense-only Recall 对比")
    print("=" * 70)

    print("\n[1/3] Ingesting PDF...")
    ingestion_service = KnowledgeIngestionService(db, vector_store)
    start = time.time()
    ingest_result = ingestion_service.ingest(
        workspace_id="default",
        source_type="paper",
        title="Intelligent Fault Diagnosis DAS Grayscale Images",
        file_path=PDF_PATH,
        origin="upload",
        enable_multimodal=False,
    )
    ingest_ms = int((time.time() - start) * 1000)
    version_id = ingest_result.get("version_id")
    source_id = ingest_result.get("source_id")

    chunk_repo = KnowledgeChunkRepository(db)
    chunks = chunk_repo.get_by_version(version_id) if version_id else []
    print(f"  Ingestion: {ingest_ms}ms, {len(chunks)} chunks, status={ingest_result.get('index_status')}")

    docx_result = None
    docx_source_id = None
    docx_chunks = []
    if os.path.exists(DOCX_PATH):
        print("\n[1b/3] Ingesting Chinese DOCX weekly report...")
        start = time.time()
        docx_result = ingestion_service.ingest(
            workspace_id="default",
            source_type="project_doc",
            title="6.1周报传感",
            file_path=DOCX_PATH,
            origin="upload",
            enable_multimodal=False,
        )
        docx_ms = int((time.time() - start) * 1000)
        docx_source_id = docx_result.get("source_id")
        docx_version_id = docx_result.get("version_id")
        docx_chunks = chunk_repo.get_by_version(docx_version_id) if docx_version_id else []
        print(
            f"  DOCX ingestion: {docx_ms}ms, {len(docx_chunks)} chunks, "
            f"status={docx_result.get('index_status')}"
        )
    else:
        print(f"\n[1b/3] DOCX not found, skipped: {DOCX_PATH}")

    # ===== 2. Load golden set =====
    all_chunks_list = [{
        "chunk_id": c.id, "chunk_index": c.chunk_index,
        "section_title": c.section_title or "", "page_start": c.page_start,
        "page_end": c.page_end, "text": c.text,
    } for c in chunks]

    from app.services.golden_set_service import resolve_golden_set
    golden = resolve_golden_set(all_chunks_list)

    # 验证
    valid_annotation = sum(1 for c in golden if c.get("relevant_chunk_ids") and c.get("case_id") != "q7_no_answer")
    annotation_source = "manual" if any("relevant_conditions" in c for c in golden) else "semi_auto"
    print(f"\n[2/3] Loaded {len(golden)} golden cases ({annotation_source}): {valid_annotation} with relevant chunks")

    # ===== 3. Compare =====
    print(f"\n[3/3] Running retrieval comparison ({len(golden)} queries)...")

    dense_svc = KnowledgeRetrievalService(vector_store, db)
    hybrid_svc = KnowledgeRetrievalService(vector_store, db)

    # 通过 KnowledgeQAService 的方式构建 evidence_pack 来获取 chunk_ids
    # 这里直接比较 retrieval 层，不走 LLM generation

    results = []

    for case in golden:
        case_id = case["case_id"]
        question = case["question"]
        relevant_ids = set(case.get("relevant_chunk_ids", []))

        # ---- Dense-only ----
        t0 = time.time()
        try:
            dense_pack = dense_svc.retrieve(
                query=question,
                workspace_id="default",
                source_ids=[source_id] if source_id else None,
                top_k=10,
                use_hybrid=False,
            )
        except Exception as e:
            dense_pack = {"items": [], "error": str(e)}
        dense_ms = int((time.time() - t0) * 1000)
        dense_items = dense_pack.get("items", [])
        dense_ids = [item.get("chunk_id", "") for item in dense_items]

        # ---- Hybrid+rerank ----
        t0 = time.time()
        try:
            # 取 10 条，才能公平计算 Hybrid recall@10；展示时仍只显示 top5。
            hybrid_pack = hybrid_svc.retrieve(
                query=question,
                workspace_id="default",
                source_ids=[source_id] if source_id else None,
                top_k=10,
                use_hybrid=True,
            )
        except Exception as e:
            print(f"  [Hybrid ERROR] {case_id}: {e}")
            hybrid_pack = {"items": [], "error": str(e)}
        hybrid_ms = int((time.time() - t0) * 1000)
        hybrid_items = hybrid_pack.get("items", [])
        hybrid_ids = [item.get("chunk_id", "") for item in hybrid_items]

        # 计算指标
        if case_id == "q7_no_answer":
            # 无答案问题不参与 recall 计算
            dense_metrics = {"recall_5": None, "mrr": None}
            hybrid_metrics = {"recall_5": None, "mrr": None}
            hit_change = "-"
        else:
            dense_recall5 = EvalMetricService.recall_at_k(dense_ids, relevant_ids, k=5)
            dense_mrr = EvalMetricService.mrr(dense_ids, relevant_ids)
            dense_recall10 = EvalMetricService.recall_at_k(dense_ids, relevant_ids, k=10)
            hybrid_recall5 = EvalMetricService.recall_at_k(hybrid_ids, relevant_ids, k=5)
            hybrid_mrr = EvalMetricService.mrr(hybrid_ids, relevant_ids)
            hybrid_recall10 = EvalMetricService.recall_at_k(hybrid_ids, relevant_ids, k=10)
            dense_metrics = {"recall_5": dense_recall5, "recall_10": dense_recall10, "mrr": dense_mrr}
            hybrid_metrics = {"recall_5": hybrid_recall5, "recall_10": hybrid_recall10, "mrr": hybrid_mrr}
            hit_change = f"{hybrid_recall5 - dense_recall5:+.2f}"

        # fusion stats
        fusion_stats = hybrid_pack.get("pipeline_meta", {}).get("fusion_stats", {})
        results.append({
            "case_id": case_id,
            "question": question[:40],
            "relevant_count": len(relevant_ids),
            "dense_ids": dense_ids[:5],
            "hybrid_ids": hybrid_ids[:5],
            "dense_recall5": dense_metrics.get("recall_5"),
            "dense_recall10": dense_metrics.get("recall_10"),
            "dense_mrr": dense_metrics.get("mrr"),
            "hybrid_recall5": hybrid_metrics.get("recall_5"),
            "hybrid_recall10": hybrid_metrics.get("recall_10"),
            "hybrid_mrr": hybrid_metrics.get("mrr"),
            "hit_change": hit_change,
            "dense_ms": dense_ms,
            "hybrid_ms": hybrid_ms,
            "fusion_stats": fusion_stats,
            "dense_error": dense_pack.get("error"),
            "hybrid_error": hybrid_pack.get("error"),
        })

    # ===== 4. Print report =====
    print("\n" + "=" * 70)
    print("  Retrieval 指标对比")
    print("=" * 70)

    valid = [r for r in results if r["case_id"] != "q7_no_answer"]

    print(f"\n{'case_id':<20} {'relevant':>8} {'dense@5':>8} {'hybrid@5':>8} {'delta':>8} {'dMRR':>6} {'hMRR':>6} {'dense_ms':>8} {'hybrid_ms':>8}")
    print("-" * 90)
    for r in results:
        if r["case_id"] == "q7_no_answer":
            print(f"{r['case_id']:<20} {'N/A':>8} {'N/A':>8} {'N/A':>8} {'-':>8} {'-':>6} {'-':>6} {r['dense_ms']:>8} {r['hybrid_ms']:>8}")
        else:
            print(
                f"{r['case_id']:<20} {r['relevant_count']:>8} "
                f"{r['dense_recall5']:>8.2f} {r['hybrid_recall5']:>8.2f} "
                f"{r['hit_change']:>8} "
                f"{r['dense_mrr']:>6.2f} {r['hybrid_mrr']:>6.2f} "
                f"{r['dense_ms']:>8} {r['hybrid_ms']:>8}"
            )

    # 汇总
    if valid:
        avg_d5 = sum(r["dense_recall5"] for r in valid) / len(valid)
        avg_h5 = sum(r["hybrid_recall5"] for r in valid) / len(valid)
        avg_d10 = sum(r["dense_recall10"] for r in valid) / len(valid)
        avg_h10 = sum(r["hybrid_recall10"] for r in valid) / len(valid)
        avg_dm = sum(r["dense_mrr"] for r in valid) / len(valid)
        avg_hm = sum(r["hybrid_mrr"] for r in valid) / len(valid)
        avg_dms = sum(r["dense_ms"] for r in valid) / len(valid)
        avg_hms = sum(r["hybrid_ms"] for r in valid) / len(valid)

        print("\n" + "=" * 70)
        print("  汇总对比")
        print("=" * 70)
        print(f"  {'指标':<25} {'Dense-only':>12} {'Hybrid+Rerank':>14} {'变化':>10}")
        print(f"  {'mean_recall@5':<25} {avg_d5:>12.4f} {avg_h5:>14.4f} {avg_h5 - avg_d5:>+10.4f}")
        print(f"  {'mean_recall@10':<25} {avg_d10:>12.4f} {avg_h10:>14.4f} {avg_h10 - avg_d10:>+10.4f}")
        print(f"  {'mean_mrr':<25} {avg_dm:>12.4f} {avg_hm:>14.4f} {avg_hm - avg_dm:>+10.4f}")
        print(f"  {'avg_latency_ms':<25} {avg_dms:>12.0f} {avg_hms:>14.0f} {((avg_hms/avg_dms)-1)*100:>+9.0f}%")

        # 打印 fusion 统计
        total_both = sum(r["fusion_stats"].get("from_both", 0) for r in valid)
        total_dense = sum(r["fusion_stats"].get("dense_only", 0) for r in valid)
        total_bm25 = sum(r["fusion_stats"].get("bm25_only", 0) for r in valid)
        print(f"\n  Hybrid Fusion 统计:")
        print(f"    两路都命中: {total_both}")
        print(f"    仅 Dense: {total_dense}")
        print(f"    仅 BM25: {total_bm25}")

    # ===== 5. Chinese DOCX smoke retrieval =====
    docx_smoke = []
    if docx_source_id:
        print("\n" + "=" * 70)
        print("  中文 DOCX 检索 Smoke Test")
        print("=" * 70)
        smoke_queries = [
            "PDEA 相位微分 互相关 定位",
            "AOM 频移 100MHz 150MHz",
            "下一步 双振动定位 频率分离",
        ]
        for query in smoke_queries:
            try:
                pack = hybrid_svc.retrieve(
                    query=query,
                    workspace_id="default",
                    source_ids=[docx_source_id],
                    top_k=3,
                    use_hybrid=True,
                )
                items = pack.get("items", [])
                print(f"\n  Query: {query}")
                print(f"  Hits: {len(items)}")
                query_hits = []
                for item in items:
                    text = (item.get("text") or "").replace("\n", " ")
                    preview = text[:120]
                    print(f"    - {item.get('chunk_id')} score={item.get('score')} {preview}")
                    query_hits.append({
                        "chunk_id": item.get("chunk_id"),
                        "score": item.get("score"),
                        "preview": preview,
                    })
                docx_smoke.append({
                    "query": query,
                    "hits": query_hits,
                    "pipeline_meta": pack.get("pipeline_meta", {}),
                })
            except Exception as e:
                print(f"  [DOCX Hybrid ERROR] {query}: {e}")
                docx_smoke.append({"query": query, "error": str(e), "hits": []})

    # 保存对比结果
    from datetime import datetime
    results_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "eval", "results"
    )
    os.makedirs(results_dir, exist_ok=True)
    comparison = {
        "timestamp": datetime.now().isoformat(),
        "pdf": PDF_PATH,
        "docx": DOCX_PATH if docx_source_id else None,
        "chunk_count": len(chunks),
        "docx_chunk_count": len(docx_chunks),
        "summary": {
            "dense": {"recall5": avg_d5, "recall10": avg_d10, "mrr": avg_dm, "latency_ms": avg_dms},
            "hybrid": {"recall5": avg_h5, "recall10": avg_h10, "mrr": avg_hm, "latency_ms": avg_hms},
        } if valid else {},
        "details": results,
        "docx_smoke": docx_smoke,
    }
    cmp_path = os.path.join(results_dir, f"comparison_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    with open(cmp_path, "w", encoding="utf-8") as f:
        json.dump(comparison, f, ensure_ascii=False, indent=2)
    print(f"\n  对比结果已保存: {cmp_path}")


if __name__ == "__main__":
    run_comparison()
