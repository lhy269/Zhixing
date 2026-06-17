"""
智能召回率测试

使用内容匹配来确定相关文档，而不是硬编码索引。
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace
from app.services.knowledge_ingestion_service import KnowledgeIngestionService
from app.services.knowledge_qa_service import KnowledgeQAService
from app.services.eval_metric_service import EvalMetricService
from app.tools.vector_store.in_memory_store import InMemoryVectorStore


def make_db():
    """创建测试数据库"""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id="default", name="默认工作区"))
    session.commit()
    return session


def find_relevant_chunks(chunks, keywords):
    """根据关键词找到相关 chunks"""
    relevant_ids = []
    for chunk in chunks:
        text_lower = chunk.text.lower()
        # 如果 chunk 包含任意关键词，认为是相关的
        if any(kw.lower() in text_lower for kw in keywords):
            relevant_ids.append(chunk.id)
    return set(relevant_ids)


def main():
    """主测试流程"""
    print("=" * 60)
    print("智能召回率测试")
    print("=" * 60)

    # 初始化
    print("\n[1/4] 初始化...")
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 上传论文
    print("\n[2/4] 上传论文...")
    pdf_path = r"C:\Users\25222\Desktop\ICAIT论文\最终\Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images.pdf"

    if not os.path.exists(pdf_path):
        print(f"  错误: 文件不存在: {pdf_path}")
        return

    ingestion_service = KnowledgeIngestionService(db, vector_store)

    try:
        result = ingestion_service.ingest(
            workspace_id="default",
            source_type="paper",
            title="DAS Fault Diagnosis",
            file_path=pdf_path,
            origin="upload",
        )

        print(f"  Chunks 数量: {result['chunks_count']}")
        print(f"  索引状态: {result['index_status']}")

        if result['index_status'] != 'indexed':
            print(f"  错误: {result.get('error', '未知错误')}")
            return

        version_id = result['version_id']

    except Exception as e:
        print(f"  上传失败: {e}")
        return

    # 获取所有 chunks
    print("\n[3/4] 获取 chunks...")
    from app.repositories.knowledge_chunk_repo import KnowledgeChunkRepository
    chunk_repo = KnowledgeChunkRepository(db)
    all_chunks = chunk_repo.get_by_version(version_id)
    print(f"  总 chunks: {len(all_chunks)}")

    # 定义测试用例（使用关键词来定义相关文档）
    test_cases = [
        {
            "question": "这篇论文的主要贡献是什么？",
            "expected_keywords": ["contribution", "propose", "novel", "MSAL-CNN", "fault diagnosis", "main", "paper"],
            "relevant_keywords": ["contribution", "propose", "novel", "main", "paper", "present", "introduce"],
        },
        {
            "question": "论文使用了什么方法？",
            "expected_keywords": ["method", "CNN", "image", "grayscale", "DAS", "approach", "technique", "model"],
            "relevant_keywords": ["method", "CNN", "convolutional", "neural", "network", "image", "approach", "model", "architecture"],
        },
        {
            "question": "实验结果如何？",
            "expected_keywords": ["accuracy", "98.93%", "result", "performance", "SVM", "precision", "recall", "F1"],
            "relevant_keywords": ["accuracy", "result", "performance", "comparison", "table", "experiment", "evaluation"],
        },
    ]

    # 知识问答 + 完整评测
    print("\n[4/4] 知识问答 + 完整评测...")
    qa_service = KnowledgeQAService(db, vector_store)

    all_metrics = []

    for i, test_case in enumerate(test_cases):
        question = test_case["question"]
        print(f"\n  测试用例 {i+1}: {question}")

        # 使用关键词找到相关 chunks
        relevant_ids = find_relevant_chunks(all_chunks, test_case["relevant_keywords"])
        print(f"  相关 chunks: {len(relevant_ids)}")

        # 执行问答
        try:
            qa_result = qa_service.ask(
                workspace_id="default",
                question=question,
                top_k=10,
            )

            # 获取检索到的 chunk IDs
            evidence_pack = qa_result.get("evidence_pack", {})
            retrieved_items = evidence_pack.get("items", [])
            retrieved_ids = [item.get("chunk_id", "") for item in retrieved_items]

            # 计算评测指标
            metrics = EvalMetricService.compute_all_metrics(
                answer=qa_result['answer'],
                evidence_pack=evidence_pack,
                citation_map=qa_result['citation_map'],
                expected_keywords=test_case["expected_keywords"],
                forbidden_claims=[],
                question=question,
                retrieved_ids=retrieved_ids,
                relevant_ids=relevant_ids,
                k=10,
            )

            all_metrics.append(metrics)

            # 打印结果
            print(f"  回答: {qa_result['answer'][:100]}...")
            print(f"  检索 chunks: {qa_result['retrieved_chunks']}")
            print(f"  ---")
            print(f"  Recall@10: {metrics.get('recall_at_k', 'N/A'):.3f}")
            print(f"  Precision@10: {metrics.get('precision_at_k', 'N/A'):.3f}")
            print(f"  MRR: {metrics.get('mrr', 'N/A'):.3f}")
            print(f"  Keyword Recall: {metrics['keyword_recall']:.3f}")
            print(f"  Faithfulness: {metrics['faithfulness']:.3f}")
            print(f"  Answer Relevance: {metrics['answer_relevance']:.3f}")
            print(f"  Hallucination Rate: {metrics['hallucination_rate']:.3f}")
            print(f"  Overall Score: {metrics['overall_score']:.3f}")

        except Exception as e:
            print(f"  问答失败: {e}")

    # 计算平均指标
    if all_metrics:
        print("\n" + "=" * 60)
        print("平均指标")
        print("=" * 60)

        avg_metrics = {}
        for key in all_metrics[0].keys():
            values = [m[key] for m in all_metrics if m[key] is not None]
            if values:
                avg_metrics[key] = sum(values) / len(values)

        print(f"  Recall@10: {avg_metrics.get('recall_at_k', 0):.3f}")
        print(f"  Precision@10: {avg_metrics.get('precision_at_k', 0):.3f}")
        print(f"  MRR: {avg_metrics.get('mrr', 0):.3f}")
        print(f"  Keyword Recall: {avg_metrics.get('keyword_recall', 0):.3f}")
        print(f"  Citation Validity: {avg_metrics.get('citation_validity', 0):.3f}")
        print(f"  Faithfulness: {avg_metrics.get('faithfulness', 0):.3f}")
        print(f"  Answer Relevance: {avg_metrics.get('answer_relevance', 0):.3f}")
        print(f"  Hallucination Rate: {avg_metrics.get('hallucination_rate', 0):.3f}")
        print(f"  Overall Score: {avg_metrics.get('overall_score', 0):.3f}")

    print("\n" + "=" * 60)
    print("测试完成！")
    print("=" * 60)

    db.close()


if __name__ == "__main__":
    main()
