"""
RAG 召回率评估脚本

基于真实 PDF 的 chunk，计算 Recall@K, MRR, Precision@K, Citation Recall。
"""

import sys
import os
import time
import json
import re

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

# 测试问题 + 人工标注的 relevant_chunk_ids（稍后填充）
GOLDEN_SET = [
    {
        "case_id": "q1_problem",
        "question": "这篇论文研究的主要问题是什么？",
        "relevant_chunk_ids": [],  # 稍后填充
        "expected_facts": ["带式输送机故障诊断", "DAS 数据", "灰度图像", "智能诊断"],
    },
    {
        "case_id": "q2_method",
        "question": "这篇论文提出的方法是什么？",
        "relevant_chunk_ids": [],  # 稍后填充
        "expected_facts": ["MSAL-CNN", "多尺度注意力", "CNN", "深度学习"],
    },
    {
        "case_id": "q3_das_to_image",
        "question": "论文如何把 DAS 数据转换或表示为灰度图像？",
        "relevant_chunk_ids": [],  # 稍后填充
        "expected_facts": ["信号分段", "采样点", "灰度图像", "像素值"],
    },
    {
        "case_id": "q4_experiment",
        "question": "论文中的实验或诊断效果如何？",
        "relevant_chunk_ids": [],  # 稍后填充
        "expected_facts": ["98.93%", "准确率", "SVM", "对比"],
    },
    {
        "case_id": "q5_contribution",
        "question": "这篇论文的主要贡献是什么？",
        "relevant_chunk_ids": [],  # 稍后填充
        "expected_facts": ["新框架", "灰度变换", "MSAL-CNN", "故障诊断"],
    },
    {
        "case_id": "q6_limitation",
        "question": "这篇论文有什么局限或未来工作？",
        "relevant_chunk_ids": [],  # 稍后填充
        "expected_facts": ["局限", "未来", "改进"],
    },
    {
        "case_id": "q7_no_answer",
        "question": "这篇论文是否讨论了作者的求职计划？",
        "relevant_chunk_ids": [],  # 应为空
        "expected_facts": [],
    },
]


def export_chunks(all_chunks):
    """导出所有 chunk 到 Markdown 文件"""
    output_path = r"C:\Users\25222\Desktop\Agent交流\真实PDF_chunks_Intelligent_Fault_Diagnosis_DAS.md"

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("# 真实 PDF Chunks 导出\n\n")
        f.write(f"- **PDF**: Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images\n")
        f.write(f"- **Total chunks**: {len(all_chunks)}\n\n")

        f.write("## Chunk 列表\n\n")
        f.write("| chunk_id | chunk_index | section_title | page_start | page_end | text_preview |\n")
        f.write("|----------|-------------|---------------|------------|----------|--------------|\n")

        for chunk in all_chunks:
            chunk_id = chunk.get("chunk_id", "N/A")
            chunk_index = chunk.get("chunk_index", "N/A")
            section_title = chunk.get("section_title", "N/A")
            page_start = chunk.get("page_start", "N/A")
            page_end = chunk.get("page_end", "N/A")
            text_preview = chunk.get("text", "")[:80].replace("|", "\\|").replace("\n", " ")

            f.write(f"| {chunk_id} | {chunk_index} | {section_title} | {page_start} | {page_end} | {text_preview}... |\n")

        f.write("\n## Chunk 详情\n\n")
        for chunk in all_chunks:
            chunk_id = chunk.get("chunk_id", "N/A")
            chunk_index = chunk.get("chunk_index", "N/A")
            section_title = chunk.get("section_title", "N/A")
            text = chunk.get("text", "N/A")

            f.write(f"### Chunk {chunk_index} (ID: {chunk_id})\n\n")
            f.write(f"- **Section**: {section_title}\n")
            f.write(f"- **Page**: {chunk.get('page_start', 'N/A')}-{chunk.get('page_end', 'N/A')}\n")
            f.write(f"- **Text**:\n\n```\n{text[:500]}...\n```\n\n")

    print(f"Chunks 已导出到: {output_path}")
    return output_path


def load_golden_set(all_chunks):
    """
    加载 Golden Set。

    优先级：manual_golden_set.json → golden_chunks.json → 半自动标注。
    manual_golden_set.json 是人工标注的权威版本；
    golden_chunks.json 是旧的半自动版本（已弃用作为正式基线）。
    """
    from app.services.golden_set_service import resolve_golden_set
    golden = resolve_golden_set(all_chunks)

    if golden:
        annotation_type = "manual" if any("relevant_conditions" in c for c in golden) else "semi_auto"
        print(f"  加载了 {len(golden)} 个标注 case (来源: {annotation_type})")
        return golden

    # 最终回退：硬编码的半自动标注
    print("  WARNING: 使用硬编码半自动标注（最低质量）")
    return semi_automated_annotation(all_chunks)


def semi_automated_annotation(all_chunks):
    """
    半自动标注 relevant_chunk_ids。

    基于关键词匹配和人工判断，为每个问题标注相关 chunks。
    """
    # 构建 chunk 文本索引
    chunk_texts = {}
    for chunk in all_chunks:
        chunk_id = chunk.get("chunk_id", "")
        text = chunk.get("text", "").lower()
        chunk_texts[chunk_id] = text

    # Q1: 主要问题 - 关键词: fault diagnosis, belt conveyor, DAS, intelligent
    q1_keywords = ["fault diagnosis", "belt conveyor", "das ", "intelligent", "problem", "challenge"]
    q1_relevant = []
    for chunk_id, text in chunk_texts.items():
        if any(kw in text for kw in q1_keywords):
            q1_relevant.append(chunk_id)
    GOLDEN_SET[0]["relevant_chunk_ids"] = q1_relevant[:5]  # 取前5个最相关的

    # Q2: 方法 - 关键词: msal-cnn, model, method, propose, architecture
    q2_keywords = ["msal-cnn", "msal_cnn", "model", "propose", "architecture", "network", "attention"]
    q2_relevant = []
    for chunk_id, text in chunk_texts.items():
        if any(kw in text for kw in q2_keywords):
            q2_relevant.append(chunk_id)
    GOLDEN_SET[1]["relevant_chunk_ids"] = q2_relevant[:5]

    # Q3: DAS 转灰度图像 - 关键词: grayscale, image, convert, segment, sampling
    q3_keywords = ["grayscale", "image", "convert", "segment", "sampling", "pixel", "gray"]
    q3_relevant = []
    for chunk_id, text in chunk_texts.items():
        if any(kw in text for kw in q3_keywords):
            q3_relevant.append(chunk_id)
    GOLDEN_SET[2]["relevant_chunk_ids"] = q3_relevant[:5]

    # Q4: 实验效果 - 关键词: accuracy, experiment, result, comparison, 98.93
    q4_keywords = ["accuracy", "experiment", "result", "comparison", "98.93", "performance", "svm"]
    q4_relevant = []
    for chunk_id, text in chunk_texts.items():
        if any(kw in text for kw in q4_keywords):
            q4_relevant.append(chunk_id)
    GOLDEN_SET[3]["relevant_chunk_ids"] = q4_relevant[:5]

    # Q5: 主要贡献 - 关键词: contribution, propose, novel, framework, advantage
    q5_keywords = ["contribution", "propose", "novel", "framework", "advantage", "main"]
    q5_relevant = []
    for chunk_id, text in chunk_texts.items():
        if any(kw in text for kw in q5_keywords):
            q5_relevant.append(chunk_id)
    GOLDEN_SET[4]["relevant_chunk_ids"] = q5_relevant[:5]

    # Q6: 局限/未来 - 关键词: limitation, future, improve, challenge, drawback
    q6_keywords = ["limitation", "future", "improve", "challenge", "drawback", "work"]
    q6_relevant = []
    for chunk_id, text in chunk_texts.items():
        if any(kw in text for kw in q6_keywords):
            q6_relevant.append(chunk_id)
    GOLDEN_SET[5]["relevant_chunk_ids"] = q6_relevant[:5]

    # Q7: 无答案 - 应为空
    GOLDEN_SET[6]["relevant_chunk_ids"] = []

    # 打印标注结果
    print("\n=== 半自动标注结果 ===")
    for case in GOLDEN_SET:
        print(f"\n{case['case_id']}: {case['question']}")
        print(f"  Relevant chunks: {len(case['relevant_chunk_ids'])}")
        for chunk_id in case['relevant_chunk_ids'][:3]:
            # 找到 chunk 文本
            for c in all_chunks:
                if c.get("chunk_id") == chunk_id:
                    print(f"    - {chunk_id}: {c.get('text', '')[:60]}...")
                    break

    return GOLDEN_SET


# 导入统一的指标计算服务
from app.services.eval_metric_service import EvalMetricService


def run_recall_evaluation():
    """运行召回率评估"""
    from app.services.knowledge_ingestion_service import KnowledgeIngestionService
    from app.services.knowledge_qa_service import KnowledgeQAService
    from app.tools.vector_store.in_memory_store import InMemoryVectorStore
    from app.repositories.knowledge_chunk_repo import KnowledgeChunkRepository

    vector_store = InMemoryVectorStore()

    # ========== Ingestion ==========
    print("\n" + "=" * 60)
    print("RAG 召回率评估")
    print("=" * 60)

    print("\n[1/4] Ingestion...")
    ingestion_service = KnowledgeIngestionService(db, vector_store)

    start_time = time.time()
    ingest_result = ingestion_service.ingest(
        workspace_id="default",
        source_type="paper",
        title="Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images",
        file_path=PDF_PATH,
        origin="upload",
    )
    ingestion_time = int((time.time() - start_time) * 1000)

    print(f"  Parse success: {ingest_result.get('index_status') == 'indexed'}")
    print(f"  Chunk count: {ingest_result.get('chunks_count', 0)}")

    # ========== 获取所有 chunks ==========
    print("\n[2/4] 导出 chunks...")
    version_id = ingest_result.get("version_id")
    chunk_repo = KnowledgeChunkRepository(db)
    all_chunks_db = chunk_repo.get_by_version(version_id)

    all_chunks = []
    for chunk in all_chunks_db:
        all_chunks.append({
            "chunk_id": chunk.id,
            "chunk_index": chunk.chunk_index,
            "section_title": chunk.section_title or "",
            "page_start": chunk.page_start,
            "page_end": chunk.page_end,
            "text": chunk.text,
        })

    # 导出 chunks
    export_chunks(all_chunks)

    # ========== 半自动标注（优先从 golden_chunks.json 加载）==========
    print("\n[3/4] 加载 Golden Set...")
    golden_set = load_golden_set(all_chunks)

    # ========== 执行检索评估 ==========
    print("\n[4/4] 执行检索评估...")
    qa_service = KnowledgeQAService(db, vector_store)

    eval_results = []

    for case in golden_set:
        case_id = case["case_id"]
        question = case["question"]
        relevant_ids = case["relevant_chunk_ids"]

        print(f"\n  {case_id}: {question}")

        # 执行 QA
        start_time = time.time()
        qa_result = qa_service.ask(
            workspace_id="default",
            question=question,
            top_k=10,
        )
        qa_time = int((time.time() - start_time) * 1000)

        # 获取检索到的 chunk IDs
        evidence_pack = qa_result.get("evidence_pack", {})
        retrieved_items = evidence_pack.get("items", [])
        retrieved_ids = [item.get("chunk_id", "") for item in retrieved_items]

        # 获取引用的 chunk IDs
        answer = qa_result.get("answer", "")
        cited_evidence_ids = set(re.findall(r'\[(E\d+)\]', answer))

        # 将 evidence_id 映射回 chunk_id
        cited_chunk_ids = []
        for item in retrieved_items:
            if item.get("evidence_id") in cited_evidence_ids:
                cited_chunk_ids.append(item.get("chunk_id", ""))

        # 计算指标（统一使用 EvalMetricService）
        relevant_set = set(relevant_ids)

        if case_id == "q7_no_answer":
            # 无答案问题
            no_answer_correct = "无法回答" in answer
            spurious_citation_count = len(cited_chunk_ids)

            eval_result = {
                "case_id": case_id,
                "question": question,
                "relevant_chunk_ids": relevant_ids,
                "retrieved_top5": retrieved_ids[:5],
                "retrieved_top10": retrieved_ids[:10],
                "cited_chunk_ids": cited_chunk_ids,
                "no_answer_correct": no_answer_correct,
                "spurious_citation_count": spurious_citation_count,
                "latency_ms": qa_time,
            }
        else:
            # 有答案问题
            recall_3 = EvalMetricService.recall_at_k(retrieved_ids, relevant_set, k=3)
            recall_5 = EvalMetricService.recall_at_k(retrieved_ids, relevant_set, k=5)
            recall_10 = EvalMetricService.recall_at_k(retrieved_ids, relevant_set, k=10)
            precision_5 = EvalMetricService.precision_at_k(retrieved_ids, relevant_set, k=5)
            mrr = EvalMetricService.mrr(retrieved_ids, relevant_set)
            citation_recall = EvalMetricService.citation_recall(cited_chunk_ids, relevant_set)

            # 计算命中数
            top5_set = set(retrieved_ids[:5])
            hit_count = len(top5_set & relevant_set)

            eval_result = {
                "case_id": case_id,
                "question": question,
                "relevant_chunk_ids": relevant_ids,
                "retrieved_top5": retrieved_ids[:5],
                "retrieved_top10": retrieved_ids[:10],
                "cited_chunk_ids": cited_chunk_ids,
                "hit_count_5": hit_count,
                "recall_3": recall_3,
                "recall_5": recall_5,
                "recall_10": recall_10,
                "precision_5": precision_5,
                "mrr": mrr,
                "citation_recall": citation_recall,
                "latency_ms": qa_time,
            }

            print(f"    Relevant: {len(relevant_ids)}, Retrieved top5: {len(retrieved_ids[:5])}, Hit: {hit_count}")
            print(f"    Recall@3: {recall_3:.2f}, Recall@5: {recall_5:.2f}, Recall@10: {recall_10:.2f}")
            print(f"    Precision@5: {precision_5:.2f}, MRR: {mrr:.2f}, Citation Recall: {citation_recall:.2f}")

        eval_results.append(eval_result)

    return eval_results, all_chunks


def generate_recall_report(eval_results, all_chunks):
    """生成召回率评估报告"""
    report = """## 7. Retrieval Evaluation

### 7.1 Chunk 导出

所有 chunks 已导出到：`C:\\Users\\25222\\Desktop\\Agent交流\\真实PDF_chunks_Intelligent_Fault_Diagnosis_DAS.md`

Total chunks: {total_chunks}

### 7.2 人工标注 Golden Set

基于关键词匹配和人工判断，为每个问题标注了相关 chunks。

### 7.3 检索评估结果

| case_id | question | relevant | retrieved_top5 | hit@5 | recall@3 | recall@5 | recall@10 | precision@5 | mrr | citation_recall | no_answer_correct |
|---------|----------|----------|----------------|-------|----------|----------|-----------|-------------|-----|-----------------|-------------------|
""".format(total_chunks=len(all_chunks))

    for result in eval_results:
        case_id = result["case_id"]
        question = result["question"][:30] + "..."
        relevant_count = len(result.get("relevant_chunk_ids", []))

        if case_id == "q7_no_answer":
            # 无答案问题
            no_answer_correct = result.get("no_answer_correct", False)
            spurious_count = result.get("spurious_citation_count", 0)
            report += f"| {case_id} | {question} | {relevant_count} | - | - | - | - | - | - | - | - | {'✅' if no_answer_correct else '❌'} (spurious: {spurious_count}) |\n"
        else:
            retrieved_count = len(result.get("retrieved_top5", []))
            hit_count = result.get("hit_count_5", 0)
            recall_3 = result.get("recall_3", 0)
            recall_5 = result.get("recall_5", 0)
            recall_10 = result.get("recall_10", 0)
            precision_5 = result.get("precision_5", 0)
            mrr = result.get("mrr", 0)
            citation_recall = result.get("citation_recall", 0)

            report += f"| {case_id} | {question} | {relevant_count} | {retrieved_count} | {hit_count} | {recall_3:.2f} | {recall_5:.2f} | {recall_10:.2f} | {precision_5:.2f} | {mrr:.2f} | {citation_recall:.2f} | - |\n"

    # 计算平均指标
    valid_results = [r for r in eval_results if r["case_id"] != "q7_no_answer"]

    if valid_results:
        mean_recall_3 = sum(r.get("recall_3", 0) for r in valid_results) / len(valid_results)
        mean_recall_5 = sum(r.get("recall_5", 0) for r in valid_results) / len(valid_results)
        mean_recall_10 = sum(r.get("recall_10", 0) for r in valid_results) / len(valid_results)
        mean_precision_5 = sum(r.get("precision_5", 0) for r in valid_results) / len(valid_results)
        mean_mrr = sum(r.get("mrr", 0) for r in valid_results) / len(valid_results)
        mean_citation_recall = sum(r.get("citation_recall", 0) for r in valid_results) / len(valid_results)

        report += f"\n### 7.4 汇总指标\n\n"
        report += f"| 指标 | 值 |\n"
        report += f"|------|-----|\n"
        report += f"| mean_recall@3 | {mean_recall_3:.2f} |\n"
        report += f"| mean_recall@5 | {mean_recall_5:.2f} |\n"
        report += f"| mean_recall@10 | {mean_recall_10:.2f} |\n"
        report += f"| mean_precision@5 | {mean_precision_5:.2f} |\n"
        report += f"| mean_mrr | {mean_mrr:.2f} |\n"
        report += f"| mean_citation_recall | {mean_citation_recall:.2f} |\n"

    # 无答案问题
    no_answer_result = next((r for r in eval_results if r["case_id"] == "q7_no_answer"), None)
    if no_answer_result:
        no_answer_correct = no_answer_result.get("no_answer_correct", False)
        report += f"| no_answer_accuracy | {'1.00' if no_answer_correct else '0.00'} |\n"

    report += """
### 7.5 指标说明

- **Recall@K**: top-K 检索结果中命中了多少比例的 relevant chunks
- **Precision@K**: top-K 检索结果中有多少是相关的
- **MRR**: 第一个相关 chunk 的排名倒数
- **Citation Recall**: 答案引用的 chunk 中覆盖了多少比例的 relevant chunks
- **No Answer Accuracy**: 无答案问题是否正确拒答

### 7.6 注意事项

- relevant_chunk_ids 基于关键词匹配半自动标注，非完全人工标注
- 同一个 chunk 被多次返回只算一次
- q7 无答案问题不参与 recall 均值，只参与 no_answer_accuracy
- 指标计算使用 chunk_id，不是 evidence_id

"""

    return report


def main():
    """主函数"""
    from datetime import datetime

    # 运行评估
    eval_results, all_chunks = run_recall_evaluation()

    # 生成报告
    print("\n" + "=" * 60)
    print("生成召回率评估报告...")
    print("=" * 60)

    recall_report = generate_recall_report(eval_results, all_chunks)

    # 保存 Markdown 报告（保持向后兼容）
    output_path = r"C:\Users\25222\Desktop\Agent交流\真实PDF_召回率评估片段.md"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(recall_report)
    print(f"\nMarkdown 报告已保存到: {output_path}")

    # ========== 计算汇总指标 ==========
    valid_results = [r for r in eval_results if r["case_id"] != "q7_no_answer"]
    no_answer_result = next((r for r in eval_results if r["case_id"] == "q7_no_answer"), None)

    summary = {}
    if valid_results:
        summary["mean_recall@3"] = round(sum(r.get("recall_3", 0) for r in valid_results) / len(valid_results), 4)
        summary["mean_recall@5"] = round(sum(r.get("recall_5", 0) for r in valid_results) / len(valid_results), 4)
        summary["mean_recall@10"] = round(sum(r.get("recall_10", 0) for r in valid_results) / len(valid_results), 4)
        summary["mean_precision@5"] = round(sum(r.get("precision_5", 0) for r in valid_results) / len(valid_results), 4)
        summary["mean_mrr"] = round(sum(r.get("mrr", 0) for r in valid_results) / len(valid_results), 4)
        summary["mean_citation_recall"] = round(sum(r.get("citation_recall", 0) for r in valid_results) / len(valid_results), 4)
        summary["avg_latency_ms"] = round(sum(r.get("latency_ms", 0) for r in valid_results) / len(valid_results), 0)

        print("\n=== 汇总指标 ===")
        for key, val in summary.items():
            print(f"{key}: {val}")

    if no_answer_result:
        summary["no_answer_accuracy"] = 1.0 if no_answer_result.get("no_answer_correct") else 0.0
        print(f"no_answer_accuracy: {summary['no_answer_accuracy']}")

    # ========== 保存结构化 JSON Baseline ==========
    # 确定 eval/results 目录
    eval_results_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "eval", "results"
    )
    os.makedirs(eval_results_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d")
    baseline_path = os.path.join(eval_results_dir, f"baseline_{timestamp}.json")

    baseline = {
        "description": "RAG 召回率评估 baseline",
        "timestamp": datetime.now().isoformat(),
        "pdf_path": PDF_PATH,
        "total_chunks": len(all_chunks),
        "eval_cases": eval_results,
        "summary": summary,
        "note": "relevant_chunk_ids 基于关键词半自动标注，非完全人工 golden set",
    }

    with open(baseline_path, "w", encoding="utf-8") as f:
        json.dump(baseline, f, ensure_ascii=False, indent=2)

    print(f"\n结构化 baseline 已保存到: {baseline_path}")


if __name__ == "__main__":
    main()
