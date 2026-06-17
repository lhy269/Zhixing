"""
论文测试脚本

测试 RAG + Wiki 功能，使用 DAS 论文作为案例。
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
from app.services.wiki_extraction_service import WikiExtractionService
from app.services.wiki_retrieval_service import WikiRetrievalService
from app.services.report_workflow_service import ReportWorkflowService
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
    print("论文 RAG + Wiki 测试")
    print("=" * 60)

    # 1. 初始化
    print("\n[1/7] 初始化...")
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 2. 上传论文
    print("\n[2/7] 上传论文...")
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

        print(f"  知识源 ID: {result['source_id']}")
        print(f"  版本 ID: {result['version_id']}")
        print(f"  Chunks 数量: {result['chunks_count']}")
        print(f"  索引状态: {result['index_status']}")

        if result['index_status'] != 'indexed':
            print(f"  错误: {result.get('error', '未知错误')}")
            return

        source_id = result['source_id']
        version_id = result['version_id']

    except Exception as e:
        print(f"  上传失败: {e}")
        return

    # 3. 查看 Chunks
    print("\n[3/7] 查看 Chunks...")
    from app.repositories.knowledge_chunk_repo import KnowledgeChunkRepository
    chunk_repo = KnowledgeChunkRepository(db)
    chunks = chunk_repo.get_by_version(version_id)

    print(f"  总共 {len(chunks)} 个 chunks")
    for i, chunk in enumerate(chunks[:3]):
        print(f"  Chunk {i}: {chunk.text[:100]}...")
        print(f"    Section: {chunk.section_title}")
        print(f"    Pages: {chunk.page_start}-{chunk.page_end}")

    # 4. 知识问答
    print("\n[4/7] 知识问答...")
    qa_service = KnowledgeQAService(db, vector_store)

    questions = [
        "这篇论文的主要贡献是什么？",
        "论文使用了什么方法进行故障诊断？",
        "实验结果如何？",
    ]

    for question in questions:
        print(f"\n  问题: {question}")
        try:
            qa_result = qa_service.ask(
                workspace_id="default",
                question=question,
                top_k=5,
            )

            print(f"  回答: {qa_result['answer'][:200]}...")
            print(f"  检索 chunks: {qa_result['retrieved_chunks']}")
            print(f"  引用: {qa_result['citation_map']}")

        except Exception as e:
            print(f"  问答失败: {e}")

    # 5. Wiki 提取
    print("\n[5/7] Wiki 提取...")
    wiki_extraction_service = WikiExtractionService(db, vector_store)

    wiki_types = [
        ("insights", "论文洞察"),
        ("glossary", "术语表"),
    ]

    for page_type, page_title in wiki_types:
        print(f"\n  提取 {page_title}...")
        try:
            wiki_result = wiki_extraction_service.extract_and_update(
                workspace_id="default",
                page_type=page_type,
                page_title=page_title,
                top_k=10,
            )

            if wiki_result.get('page'):
                print(f"    页面 ID: {wiki_result['page'].id}")
                print(f"    条目数量: {len(wiki_result.get('items', []))}")
            else:
                print(f"    提取失败: {wiki_result.get('error', '未知错误')}")

        except Exception as e:
            print(f"    提取失败: {e}")

    # 6. 查看 Wiki
    print("\n[6/7] 查看 Wiki...")
    wiki_retrieval_service = WikiRetrievalService(db)

    wiki_search = wiki_retrieval_service.search(workspace_id="default")
    print(f"  Wiki 页面数量: {len(wiki_search['pages'])}")
    print(f"  Wiki 条目数量: {wiki_search['total']}")

    for page in wiki_search['pages']:
        print(f"    - {page['title']} ({page['page_type']})")

    # 7. 评测指标
    print("\n[7/7] 计算评测指标...")

    # 使用最后一个问题的结果进行评测
    if qa_result:
        metrics = EvalMetricService.compute_all_metrics(
            answer=qa_result['answer'],
            evidence_pack=qa_result['evidence_pack'],
            citation_map=qa_result['citation_map'],
            expected_keywords=["故障诊断", "DAS", "皮带输送机"],
            forbidden_claims=[],
            question=questions[-1],
        )

        print(f"  Keyword Recall: {metrics['keyword_recall']:.2f}")
        print(f"  Citation Validity: {metrics['citation_validity']:.2f}")
        print(f"  Evidence Coverage: {metrics['evidence_coverage']:.2f}")
        print(f"  Faithfulness: {metrics['faithfulness']:.2f}")
        print(f"  Answer Relevance: {metrics['answer_relevance']:.2f}")
        print(f"  Hallucination Rate: {metrics['hallucination_rate']:.2f}")
        print(f"  Overall Score: {metrics['overall_score']:.2f}")

    print("\n" + "=" * 60)
    print("测试完成！")
    print("=" * 60)

    db.close()


if __name__ == "__main__":
    main()
