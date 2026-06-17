"""
PDF-to-Markdown 质量评估脚本

支持两种模式：
- fast mode：不调用 LLM QA，不生成图像描述，只评估 parse/chunk/metadata/filter
- full mode：允许调用 LLM 和 vision，用于人工验收
"""

import sys
import os
import time
import argparse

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


def run_fast_mode():
    """
    Fast mode：不调用 LLM QA，只评估 parse/chunk/metadata/filter。
    """
    from app.services.knowledge_ingestion_service import KnowledgeIngestionService
    from app.tools.vector_store.in_memory_store import InMemoryVectorStore
    from app.repositories.knowledge_chunk_repo import KnowledgeChunkRepository

    vector_store = InMemoryVectorStore()

    print("=" * 60)
    print("PDF-to-Markdown 质量评估 (Fast Mode)")
    print("=" * 60)

    # ========== Ingestion ==========
    print("\n[1/3] Ingestion...")
    ingestion_service = KnowledgeIngestionService(db, vector_store)

    start_time = time.time()
    ingest_result = ingestion_service.ingest(
        workspace_id="default",
        source_type="paper",
        title="Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images",
        file_path=PDF_PATH,
        origin="upload",
        enable_multimodal=False,  # Fast mode: 不调用 vision_client
    )
    ingestion_time = int((time.time() - start_time) * 1000)

    print(f"  Parse success: {ingest_result.get('index_status') == 'indexed'}")
    print(f"  Chunk count: {ingest_result.get('chunks_count', 0)}")
    print(f"  Parse time: {ingestion_time}ms")

    # ========== 获取 parser metadata ==========
    print("\n[2/3] 分析 parser metadata...")
    metadata = ingest_result.get("metadata", {})

    total_pages = metadata.get("total_pages", "N/A")
    body_block_count = metadata.get("body_block_count", "N/A")
    heading_count = metadata.get("heading_count", "N/A")
    table_block_count = metadata.get("table_block_count", "N/A")
    image_description_block_count = metadata.get("image_description_block_count", "N/A")
    reference_block_count = metadata.get("reference_block_count", "N/A")

    print(f"  total_pages: {total_pages}")
    print(f"  body_block_count: {body_block_count}")
    print(f"  heading_count: {heading_count}")
    print(f"  table_block_count: {table_block_count}")
    print(f"  image_description_block_count: {image_description_block_count}")
    print(f"  reference_block_count: {reference_block_count}")

    # ========== 获取 chunks ==========
    print("\n[3/3] 分析 chunks...")
    version_id = ingest_result.get("version_id")
    chunk_repo = KnowledgeChunkRepository(db)
    all_chunks = chunk_repo.get_by_version(version_id)

    # 统计
    total_chunks = len(all_chunks)
    chunks_with_page = sum(1 for c in all_chunks if c.page_start is not None)
    chunks_with_page_ratio = chunks_with_page / total_chunks if total_chunks > 0 else 0

    # 统计 block_types 和 metadata
    reference_chunks = 0
    image_description_chunks = 0
    table_chunks = 0
    metadata_consistent = True

    for chunk in all_chunks:
        chunk_metadata = chunk.metadata_json or {}

        # 检查 metadata 字段是否存在
        if "block_types" not in chunk_metadata:
            metadata_consistent = False
        if "is_reference" not in chunk_metadata:
            metadata_consistent = False

        if chunk_metadata.get("is_reference"):
            reference_chunks += 1
        if chunk_metadata.get("contains_image_description"):
            image_description_chunks += 1
        if chunk_metadata.get("contains_table"):
            table_chunks += 1

    # ========== 展示 chunk 示例 ==========
    print("\n=== Chunk 示例 ===")
    for i, chunk in enumerate(all_chunks[:5]):
        chunk_metadata = chunk.metadata_json or {}
        print(f"\nChunk {i + 1}:")
        print(f"  chunk_id: {chunk.id}")
        print(f"  page_start: {chunk.page_start}")
        print(f"  page_end: {chunk.page_end}")
        print(f"  section_title: {chunk.section_title}")
        print(f"  block_types: {chunk_metadata.get('block_types', 'N/A')}")
        print(f"  is_reference: {chunk_metadata.get('is_reference', 'N/A')}")
        print(f"  is_figure_caption: {chunk_metadata.get('is_figure_caption', 'N/A')}")
        print(f"  is_table: {chunk_metadata.get('is_table', 'N/A')}")
        print(f"  text_preview: {chunk.text[:100]}...")

    # ========== 检查 vector payload 一致性 ==========
    print("\n=== Vector Payload 一致性检查 ===")

    # 获取向量库中的数据
    vector_chunks = vector_store.collections.get("knowledge_chunks", {})
    vector_count = len(vector_chunks)
    db_count = total_chunks

    print(f"  DB chunks: {db_count}")
    print(f"  Vector chunks: {vector_count}")
    print(f"  一致性: {'OK' if db_count == vector_count else 'FAIL'}")

    # 检查 payload 中的 is_reference 字段
    vector_with_is_ref = sum(
        1 for v in vector_chunks.values()
        if "is_reference" in v.get("payload", {})
    )
    print(f"  Vector with is_reference: {vector_with_is_ref}/{vector_count}")

    # ========== 生成报告 ==========
    print("\n" + "=" * 60)
    print("生成质量报告...")
    print("=" * 60)

    report = f"""# PDF-to-Markdown 质量评估报告 (Fast Mode)

## 1. 测试对象

- **PDF**: Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images
- **路径**: `{PDF_PATH}`
- **评估模式**: Fast Mode（不调用 LLM QA）

## 2. 解析统计

| 指标 | 值 |
|------|-----|
| total_pages | {total_pages} |
| body_block_count | {body_block_count} |
| heading_count | {heading_count} |
| table_block_count | {table_block_count} |
| image_description_block_count | {image_description_block_count} |
| reference_block_count | {reference_block_count} |

## 3. Chunk 统计

| 指标 | 值 |
|------|-----|
| chunk_count | {total_chunks} |
| chunks_with_page | {chunks_with_page} |
| chunks_with_page_ratio | {chunks_with_page_ratio:.2%} |
| reference_chunks | {reference_chunks} |
| image_description_chunks | {image_description_chunks} |
| table_chunks | {table_chunks} |

## 4. Chunk 示例

"""

    for i, chunk in enumerate(all_chunks[:5]):
        chunk_metadata = chunk.metadata_json or {}
        report += f"""### Chunk {i + 1}

| 字段 | 值 |
|------|-----|
| chunk_id | {chunk.id} |
| page_start | {chunk.page_start} |
| page_end | {chunk.page_end} |
| section_title | {chunk.section_title or 'N/A'} |
| block_types | {chunk_metadata.get('block_types', 'N/A')} |
| is_reference | {chunk_metadata.get('is_reference', 'N/A')} |
| is_figure_caption | {chunk_metadata.get('is_figure_caption', 'N/A')} |
| is_table | {chunk_metadata.get('is_table', 'N/A')} |
| text_preview | {chunk.text[:150]}... |

"""

    report += f"""## 5. Metadata 一致性检查

| 检查项 | 结果 |
|--------|------|
| DB chunks | {db_count} |
| Vector chunks | {vector_count} |
| 数量一致 | {'✅' if db_count == vector_count else '❌'} |
| metadata_json 完整 | {'✅' if metadata_consistent else '❌'} |
| Vector payload 包含 is_reference | {vector_with_is_ref}/{vector_count} |

## 6. 质量阈值检查

| 阈值 | 实际值 | 状态 |
|------|--------|------|
| chunks_with_page_ratio >= 0.9 | {chunks_with_page_ratio:.2%} | {'✅' if chunks_with_page_ratio >= 0.9 else '❌'} |
| metadata_consistent | {'True' if metadata_consistent else 'False'} | {'✅' if metadata_consistent else '❌'} |
| DB count == Vector count | {'True' if db_count == vector_count else 'False'} | {'✅' if db_count == vector_count else '❌'} |

## 7. 结论

"""
    if chunks_with_page_ratio >= 0.9 and metadata_consistent and db_count == vector_count:
        report += """**所有质量阈值都达到要求！**

- ✅ Chunks 保留了页码信息
- ✅ metadata_json 包含完整字段
- ✅ DB 和 Vector 数据一致

PDF-to-Markdown 质量提升成功。
"""
    else:
        report += """**部分质量阈值未达到要求。**

需要进一步优化：
"""
        if chunks_with_page_ratio < 0.9:
            report += "- ❌ chunks_with_page_ratio 需要提升\n"
        if not metadata_consistent:
            report += "- ❌ metadata_json 字段不完整\n"
        if db_count != vector_count:
            report += "- ❌ DB 和 Vector 数据不一致\n"

    report += f"""
---

*报告生成时间: 2026-06-07*
*评估模式: Fast Mode*
"""

    # 保存报告
    output_path = r"C:\Users\25222\Desktop\Agent交流\PDF_to_Markdown质量评估_Intelligent_Fault_Diagnosis_DAS.md"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"\n报告已保存到: {output_path}")

    # 打印汇总
    print("\n=== 汇总 ===")
    print(f"total_pages: {total_pages}")
    print(f"chunk_count: {total_chunks}")
    print(f"chunks_with_page_ratio: {chunks_with_page_ratio:.2%}")
    print(f"metadata_consistent: {metadata_consistent}")
    print(f"DB count == Vector count: {db_count == vector_count}")


def run_full_mode():
    """
    Full mode：允许调用 LLM QA，用于人工验收。
    """
    from app.services.knowledge_ingestion_service import KnowledgeIngestionService
    from app.services.knowledge_qa_service import KnowledgeQAService
    from app.tools.vector_store.in_memory_store import InMemoryVectorStore
    from app.repositories.knowledge_chunk_repo import KnowledgeChunkRepository

    vector_store = InMemoryVectorStore()

    print("=" * 60)
    print("PDF-to-Markdown 质量评估 (Full Mode)")
    print("=" * 60)

    # ========== Ingestion ==========
    print("\n[1/4] Ingestion...")
    ingestion_service = KnowledgeIngestionService(db, vector_store)

    start_time = time.time()
    ingest_result = ingestion_service.ingest(
        workspace_id="default",
        source_type="paper",
        title="Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images",
        file_path=PDF_PATH,
        origin="upload",
        enable_multimodal=True,  # Full mode: 启用 vision_client
    )
    ingestion_time = int((time.time() - start_time) * 1000)

    print(f"  Parse success: {ingest_result.get('index_status') == 'indexed'}")
    print(f"  Chunk count: {ingest_result.get('chunks_count', 0)}")

    # ========== 获取 parser metadata ==========
    print("\n[2/4] 分析 parser metadata...")
    metadata = ingest_result.get("metadata", {})
    version_id = ingest_result.get("version_id")
    chunk_repo = KnowledgeChunkRepository(db)
    all_chunks = chunk_repo.get_by_version(version_id)

    # 统计
    total_chunks = len(all_chunks)
    chunks_with_page = sum(1 for c in all_chunks if c.page_start is not None)
    chunks_with_page_ratio = chunks_with_page / total_chunks if total_chunks > 0 else 0

    # ========== QA 测试 ==========
    print("\n[3/4] QA 测试...")
    qa_service = KnowledgeQAService(db, vector_store)

    test_questions = [
        "这篇论文研究的主要问题是什么？",
        "这篇论文提出的方法是什么？",
    ]

    references_in_topk = 0
    image_descriptions_in_topk = 0

    for question in test_questions:
        qa_result = qa_service.ask(
            workspace_id="default",
            question=question,
            top_k=5,
        )

        evidence_pack = qa_result.get("evidence_pack", {})
        items = evidence_pack.get("items", [])

        for item in items:
            chunk_id = item.get("chunk_id", "")
            for chunk in all_chunks:
                if chunk.id == chunk_id:
                    chunk_metadata = chunk.metadata_json or {}
                    if chunk_metadata.get("is_reference"):
                        references_in_topk += 1
                    if chunk_metadata.get("contains_image_description"):
                        image_descriptions_in_topk += 1
                    break

    # ========== 展示 chunk 示例 ==========
    print("\n[4/4] Chunk 示例...")
    for i, chunk in enumerate(all_chunks[:5]):
        chunk_metadata = chunk.metadata_json or {}
        print(f"\nChunk {i + 1}:")
        print(f"  chunk_id: {chunk.id}")
        print(f"  page_start: {chunk.page_start}")
        print(f"  page_end: {chunk.page_end}")
        print(f"  section_title: {chunk.section_title}")
        print(f"  block_types: {chunk_metadata.get('block_types', 'N/A')}")
        print(f"  text_preview: {chunk.text[:100]}...")

    # ========== 检查一致性 ==========
    vector_chunks = vector_store.collections.get("knowledge_chunks", {})
    vector_count = len(vector_chunks)
    db_count = total_chunks
    metadata_consistent = all(
        "block_types" in (c.metadata_json or {})
        for c in all_chunks
    )

    # ========== 生成报告 ==========
    print("\n" + "=" * 60)
    print("生成质量报告...")
    print("=" * 60)

    report = f"""# PDF-to-Markdown 质量评估报告 (Full Mode)

## 1. 测试对象

- **PDF**: Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images
- **路径**: `{PDF_PATH}`
- **评估模式**: Full Mode（包含 LLM QA 测试）

## 2. 解析统计

| 指标 | 值 |
|------|-----|
| total_pages | {metadata.get('total_pages', 'N/A')} |
| body_block_count | {metadata.get('body_block_count', 'N/A')} |
| heading_count | {metadata.get('heading_count', 'N/A')} |
| table_block_count | {metadata.get('table_block_count', 'N/A')} |
| image_description_block_count | {metadata.get('image_description_block_count', 'N/A')} |
| reference_block_count | {metadata.get('reference_block_count', 'N/A')} |

## 3. Chunk 统计

| 指标 | 值 |
|------|-----|
| chunk_count | {total_chunks} |
| chunks_with_page | {chunks_with_page} |
| chunks_with_page_ratio | {chunks_with_page_ratio:.2%} |

## 4. Chunk 示例

"""

    for i, chunk in enumerate(all_chunks[:5]):
        chunk_metadata = chunk.metadata_json or {}
        report += f"""### Chunk {i + 1}

| 字段 | 值 |
|------|-----|
| chunk_id | {chunk.id} |
| page_start | {chunk.page_start} |
| page_end | {chunk.page_end} |
| section_title | {chunk.section_title or 'N/A'} |
| block_types | {chunk_metadata.get('block_types', 'N/A')} |
| is_reference | {chunk_metadata.get('is_reference', 'N/A')} |
| is_figure_caption | {chunk_metadata.get('is_figure_caption', 'N/A')} |
| is_table | {chunk_metadata.get('is_table', 'N/A')} |
| text_preview | {chunk.text[:150]}... |

"""

    report += f"""## 5. QA 过滤统计

| 指标 | 值 |
|------|-----|
| references_in_qa_topk_count | {references_in_topk} |
| image_description_in_qa_topk_count | {image_descriptions_in_topk} |

## 6. Metadata 一致性检查

| 检查项 | 结果 |
|--------|------|
| DB chunks | {db_count} |
| Vector chunks | {vector_count} |
| 数量一致 | {'✅' if db_count == vector_count else '❌'} |
| metadata_json 完整 | {'✅' if metadata_consistent else '❌'} |

## 7. 质量阈值检查

| 阈值 | 实际值 | 状态 |
|------|--------|------|
| chunks_with_page_ratio >= 0.9 | {chunks_with_page_ratio:.2%} | {'✅' if chunks_with_page_ratio >= 0.9 else '❌'} |
| references_in_qa_topk_count = 0 | {references_in_topk} | {'✅' if references_in_topk == 0 else '❌'} |
| image_description_in_qa_topk_count = 0 | {image_descriptions_in_topk} | {'✅' if image_descriptions_in_topk == 0 else '❌'} |
| metadata_consistent | {'True' if metadata_consistent else 'False'} | {'✅' if metadata_consistent else '❌'} |
| DB count == Vector count | {'True' if db_count == vector_count else 'False'} | {'✅' if db_count == vector_count else '❌'} |

## 8. 结论

"""
    if (chunks_with_page_ratio >= 0.9 and
        references_in_topk == 0 and
        image_descriptions_in_topk == 0 and
        metadata_consistent and
        db_count == vector_count):
        report += """**所有质量阈值都达到要求！**

- ✅ Chunks 保留了页码信息
- ✅ QA 默认过滤了 References
- ✅ QA 默认过滤了图像描述
- ✅ metadata_json 包含完整字段
- ✅ DB 和 Vector 数据一致

PDF-to-Markdown 质量提升成功。
"""
    else:
        report += """**部分质量阈值未达到要求。**

需要进一步优化：
"""
        if chunks_with_page_ratio < 0.9:
            report += "- ❌ chunks_with_page_ratio 需要提升\n"
        if references_in_topk > 0:
            report += "- ❌ references_in_qa_topk_count 需要降为 0\n"
        if image_descriptions_in_topk > 0:
            report += "- ❌ image_description_in_qa_topk_count 需要降为 0\n"
        if not metadata_consistent:
            report += "- ❌ metadata_json 字段不完整\n"
        if db_count != vector_count:
            report += "- ❌ DB 和 Vector 数据不一致\n"

    report += f"""
---

*报告生成时间: 2026-06-07*
*评估模式: Full Mode*
"""

    # 保存报告
    output_path = r"C:\Users\25222\Desktop\Agent交流\PDF_to_Markdown质量评估_Intelligent_Fault_Diagnosis_DAS_FullMode.md"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"\n报告已保存到: {output_path}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="PDF-to-Markdown 质量评估")
    parser.add_argument(
        "--mode",
        choices=["fast", "full"],
        default="fast",
        help="评估模式：fast（默认，不调用 LLM）或 full（调用 LLM QA）",
    )
    args = parser.parse_args()

    if args.mode == "fast":
        run_fast_mode()
    else:
        run_full_mode()


if __name__ == "__main__":
    main()
