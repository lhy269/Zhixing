"""
分析 chunk 质量

分析当前 chunk 分割的效果。
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace
from app.services.knowledge_ingestion_service import KnowledgeIngestionService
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
    """分析 chunk 质量"""
    print("=" * 60)
    print("Chunk 质量分析")
    print("=" * 60)

    # 初始化
    db = make_db()
    vector_store = InMemoryVectorStore()

    # 上传论文
    pdf_path = r"C:\Users\25222\Desktop\ICAIT论文\最终\Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images.pdf"

    if not os.path.exists(pdf_path):
        print(f"错误: 文件不存在: {pdf_path}")
        return

    ingestion_service = KnowledgeIngestionService(db, vector_store)

    print("\n[1/3] 上传论文...")
    result = ingestion_service.ingest(
        workspace_id="default",
        source_type="paper",
        title="DAS Fault Diagnosis",
        file_path=pdf_path,
        origin="upload",
    )

    print(f"  Chunks 数量: {result['chunks_count']}")

    # 获取 chunks
    from app.repositories.knowledge_chunk_repo import KnowledgeChunkRepository
    chunk_repo = KnowledgeChunkRepository(db)
    chunks = chunk_repo.get_by_version(result['version_id'])

    # 分析 chunk 统计
    print("\n[2/3] Chunk 统计分析...")

    text_lengths = [len(chunk.text) for chunk in chunks]
    token_counts = [chunk.token_count or 0 for chunk in chunks]

    print(f"  总 chunks: {len(chunks)}")
    print(f"  平均文本长度: {sum(text_lengths) / len(text_lengths):.0f} 字符")
    print(f"  最短 chunk: {min(text_lengths)} 字符")
    print(f"  最长 chunk: {max(text_lengths)} 字符")
    print(f"  平均 token 数: {sum(token_counts) / len(token_counts):.0f}")

    # 显示每个 chunk 的详细信息
    print("\n[3/3] Chunk 详细信息...")
    print("-" * 60)

    for i, chunk in enumerate(chunks):
        section = chunk.section_title or "无章节"
        text_preview = chunk.text[:80].replace('\n', ' ')
        print(f"Chunk {i:2d} | {chunk.token_count:4d} tokens | {section:20s} | {text_preview}...")

    # 分析章节分布
    print("\n" + "=" * 60)
    print("章节分布")
    print("=" * 60)

    section_counts = {}
    for chunk in chunks:
        section = chunk.section_title or "无章节"
        section_counts[section] = section_counts.get(section, 0) + 1

    for section, count in sorted(section_counts.items(), key=lambda x: -x[1]):
        print(f"  {section}: {count} chunks")

    # 问题诊断
    print("\n" + "=" * 60)
    print("问题诊断")
    print("=" * 60)

    # 检查是否有过短的 chunk
    short_chunks = [c for c in chunks if len(c.text) < 100]
    if short_chunks:
        print(f"  ⚠️ 过短的 chunk (< 100 字符): {len(short_chunks)} 个")

    # 检查是否有过长的 chunk
    long_chunks = [c for c in chunks if len(c.text) > 2000]
    if long_chunks:
        print(f"  ⚠️ 过长的 chunk (> 2000 字符): {len(long_chunks)} 个")

    # 检查章节标题
    no_section = [c for c in chunks if not c.section_title]
    if no_section:
        print(f"  ⚠️ 无章节标题的 chunk: {len(no_section)} 个")

    db.close()


if __name__ == "__main__":
    main()
