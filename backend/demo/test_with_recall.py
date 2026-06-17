"""
带召回率计算的测试脚本

测试 RAG + Wiki 功能，包含完整的评测指标。
"""

import sys
import os
import json

# 添加项目路径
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


def main():
    """主测试流程"""
    print("=" * 60)
    print("带召回率计算的 RAG 测试")
    print("=" * 60)

    # 1. 初始化
    print("\n[1/4] 初始化...")
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 2. 上传论文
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
            title="Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images",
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

    # 3. 获取所有 chunks 作为相关文档集合
    print("\n[3/4] 获取 chunks...")
    from app.repositories.knowledge_chunk_repo import KnowledgeChunkRepository
    chunk_repo = KnowledgeChunkRepository(db)
    all_chunks = chunk_repo.get_by_version(version_id)

    # 构建相关文档集合（这里假设所有 chunks 都是相关的）
    # 在实际场景中，需要人工标注哪些 chunks 与问题相关
    all_chunk_ids = [chunk.id for chunk in all_chunks]
    print(f"  总 chunks: {len(all_chunk_ids)}")

    # 4. 知识问答 + 完整评测
    print("\n[4/4] 知识问答 + 完整评测...")
    qa_service = KnowledgeQAService(db, vector_store)

    # 定义测试用例
    test_cases = [
        {
            "question": "这篇论文的主要贡献是什么？",
            "expected_keywords": ["故障诊断", "DAS", "深度学习", "灰度图像"],
            "relevant_chunk_indices": [0, 1, 2, 3, 4, 5],  # 假设这些 chunks 是相关的
        },
        {
            "question": "论文使用了什么方法？",
            "expected_keywords": ["CNN", "图像", "特征提取"],
            "relevant_chunk_indices": [3, 4, 5, 6, 7, 8],
        },
        {
            "question": "实验结果如何？",
            "expected_keywords": ["准确率", "98%", "SVM"],
            "relevant_chunk_indices": [10, 11, 12, 13, 14, 15],
        },
    ]

    all_metrics = []

    for i, test_case in enumerate(test_cases):
        question = test_case["question"]
        print(f"\n  测试用例 {i+1}: {question}")

        # 构建相关文档 ID 集合
        relevant_indices = test_case["relevant_chunk_indices"]
        relevant_ids = set()
        for idx in relevant_indices:
            if idx < len(all_chunks):
                relevant_ids.add(all_chunks[idx].id)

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
            print(f"  相关 chunks: {len(relevant_ids)}")
            print(f"  ---")
            print(f"  Recall@10: {metrics.get('recall_at_k', 'N/A')}")
            print(f"  Precision@10: {metrics.get('precision_at_k', 'N/A')}")
            print(f"  MRR: {metrics.get('mrr', 'N/A')}")
            print(f"  Keyword Recall: {metrics['keyword_recall']:.2f}")
            print(f"  Citation Validity: {metrics['citation_validity']:.2f}")
            print(f"  Faithfulness: {metrics['faithfulness']:.2f}")
            print(f"  Answer Relevance: {metrics['answer_relevance']:.2f}")
            print(f"  Hallucination Rate: {metrics['hallucination_rate']:.2f}")
            print(f"  Overall Score: {metrics['overall_score']:.2f}")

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

        print(f"  Recall@10: {avg_metrics.get('recall_at_k', 'N/A')}")
        print(f"  Precision@10: {avg_metrics.get('precision_at_k', 'N/A')}")
        print(f"  MRR: {avg_metrics.get('mrr', 'N/A')}")
        print(f"  Keyword Recall: {avg_metrics.get('keyword_recall', 0):.2f}")
        print(f"  Citation Validity: {avg_metrics.get('citation_validity', 0):.2f}")
        print(f"  Faithfulness: {avg_metrics.get('faithfulness', 0):.2f}")
        print(f"  Answer Relevance: {avg_metrics.get('answer_relevance', 0):.2f}")
        print(f"  Hallucination Rate: {avg_metrics.get('hallucination_rate', 0):.2f}")
        print(f"  Overall Score: {avg_metrics.get('overall_score', 0):.2f}")

    print("\n" + "=" * 60)
    print("测试完成！")
    print("=" * 60)

    db.close()


if __name__ == "__main__":
    main()
