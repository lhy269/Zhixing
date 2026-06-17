"""
Knowledge Ingestion 测试

测试入库流程的各个环节。
"""

import pytest
from unittest.mock import MagicMock, patch
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.workspace import Workspace
from app.services.knowledge_ingestion_service import KnowledgeIngestionService
from app.services.knowledge_parser_service import KnowledgeParserService
from app.services.knowledge_chunking_service import KnowledgeChunkingService
from app.services.vector_index_service import VectorIndexService
from app.tools.vector_store.in_memory_store import InMemoryVectorStore


def make_db():
    """创建测试数据库"""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id="default", name="默认工作区"))
    session.commit()
    return session


def test_parser_service_parse_text():
    """测试解析服务解析文本内容"""
    service = KnowledgeParserService()

    result = service.parse(
        text_content="这是一段测试文本，用于验证解析服务的功能。",
        source_type="meeting_note",
    )

    assert result["text"] == "这是一段测试文本，用于验证解析服务的功能。"
    assert result["char_count"] > 0
    assert result["content_hash"] is not None
    assert result["parser_name"] == "text_reader"
    assert result["parser_version"] == "1"
    assert result["metadata"]["source_type"] == "meeting_note"


def test_parser_service_rejects_empty_text():
    """测试解析服务拒绝空文本"""
    service = KnowledgeParserService()

    with pytest.raises(ValueError, match="文本内容不能为空"):
        service.parse(text_content="", source_type="generic")


def test_parser_service_requires_input():
    """测试解析服务要求至少一个输入"""
    service = KnowledgeParserService()

    with pytest.raises(ValueError, match="必须提供 file_path 或 text_content 之一"):
        service.parse(source_type="generic")


def test_chunking_service_chunks_text():
    """测试分块服务切分文本"""
    service = KnowledgeChunkingService()

    # 创建一个足够长的文本
    text = "这是一段测试文本。" * 100

    chunks = service.chunk(text=text, chunk_size=200, overlap=50, source_type="generic")

    assert len(chunks) > 0
    for chunk in chunks:
        assert "chunk_index" in chunk
        assert "text" in chunk
        assert "section_title" in chunk
        assert "token_count" in chunk
        assert len(chunk["text"]) >= 50  # 最小 chunk 长度


def test_chunking_service_handles_empty_text():
    """测试分块服务处理空文本"""
    service = KnowledgeChunkingService()

    chunks = service.chunk(text="", source_type="generic")
    assert chunks == []


def test_chunking_service_chunks_by_sections():
    """测试分块服务按章节切分"""
    service = KnowledgeChunkingService()

    text = """# 第一章 引言

这是引言的内容，介绍项目的背景和目标。本项目旨在构建一个面向知识研发流程的交互式 AI Agent 工作台。
通过集成多种工具和模型，帮助用户更高效地进行文献检索、论文分析、项目对齐等任务。
系统支持多种知识源类型，包括论文、会议纪要、项目文档等。

# 第二章 方法

这是方法的内容，描述具体的技术方案。我们采用了 RAG（检索增强生成）技术栈，
结合向量数据库和大语言模型，实现了基于证据的问答系统。
系统的核心组件包括：知识解析器、文本分块器、向量索引服务、检索服务等。

# 第三章 结果

这是结果的内容，展示实验数据和分析。实验结果表明，我们的系统在多个评测指标上都取得了显著的提升。
特别是在证据覆盖率和引用有效性方面，系统表现优异。
"""

    chunks = service.chunk(text=text, chunk_size=500, overlap=50, source_type="paper")

    assert len(chunks) > 0
    # 验证章节标题被正确识别
    section_titles = [c["section_title"] for c in chunks]
    assert any("引言" in t for t in section_titles if t)


def test_vector_index_service_indexes_chunks():
    """测试向量索引服务索引 chunks"""
    db = make_db()
    vector_store = InMemoryVectorStore()
    service = VectorIndexService(vector_store, db)

    chunks = [
        {
            "chunk_index": 0,
            "text": "这是第一个 chunk",
            "section_title": "引言",
            "page_start": 1,
            "page_end": 1,
            "token_count": 10,
        },
        {
            "chunk_index": 1,
            "text": "这是第二个 chunk",
            "section_title": "方法",
            "page_start": 2,
            "page_end": 2,
            "token_count": 10,
        },
    ]

    # Mock embedding_client
    with patch("app.services.vector_index_service._get_embedding_client") as mock_client:
        mock_client.embed_batch.return_value = [
            [0.1, 0.2, 0.3],
            [0.4, 0.5, 0.6],
        ]

        result = service.index_chunks(
            chunks=chunks,
            version_id="version-1",
            source_id="source-1",
            workspace_id="default",
            source_title="测试文档",
        )

    assert result["indexed_count"] == 2
    assert len(result["point_ids"]) == 2
    assert "version-1:0" in result["point_ids"]
    assert "version-1:1" in result["point_ids"]

    db.close()


def test_ingestion_service_ingest_text():
    """测试入库服务摄入文本内容"""
    db = make_db()
    vector_store = InMemoryVectorStore()
    service = KnowledgeIngestionService(db, vector_store)

    # 创建足够长的文本以确保分块结果不为空
    text_content = """会议主题：项目进展讨论。

参会人员：张三、李四、王五、赵六。

主要议题：

1. 数据标注进度
目前数据标注工作已经完成了80%的进度。其中，训练集标注完成95%，验证集标注完成85%，测试集标注完成70%。
主要的困难在于部分数据的标注质量需要进一步提升，特别是边界情况的处理。
建议增加标注质量检查的频率，并建立标注质量评估标准。

2. 模型训练计划
模型训练计划分为三个阶段：
第一阶段：使用现有数据进行基线模型训练，预计需要2周时间。
第二阶段：使用增强数据进行模型微调，预计需要3周时间。
第三阶段：进行模型评估和优化，预计需要1周时间。
总计需要6周时间完成整个训练流程。

3. 风险评估
主要风险包括：
- 数据标注质量不达标，可能导致模型性能下降
- 训练时间可能超出预期，需要提前准备计算资源
- 模型泛化能力不足，需要增加数据多样性

4. 下一步计划
- 完成剩余20%的数据标注工作
- 启动基线模型训练
- 建立模型评估指标体系
- 准备模型部署环境"""

    # Mock embedding_client
    with patch("app.services.vector_index_service._get_embedding_client") as mock_client:
        mock_client.embed_batch.return_value = [
            [0.1, 0.2, 0.3],
            [0.4, 0.5, 0.6],
            [0.7, 0.8, 0.9],
        ]

        result = service.ingest(
            workspace_id="default",
            source_type="meeting_note",
            title="测试会议纪要",
            text_content=text_content,
        )

    assert result["index_status"] == "indexed"
    assert result["source_id"] is not None
    assert result["version_id"] is not None
    assert result["chunks_count"] > 0

    db.close()


def test_ingestion_service_rejects_empty_content():
    """测试入库服务拒绝空内容"""
    db = make_db()
    vector_store = InMemoryVectorStore()
    service = KnowledgeIngestionService(db, vector_store)

    result = service.ingest(
        workspace_id="default",
        source_type="meeting_note",
        title="空文档",
        text_content="",
    )

    assert result["index_status"] == "failed"
    assert "解析失败" in result.get("error", "")

    db.close()


def test_ingestion_service_reindexes_source():
    """测试入库服务重新索引"""
    db = make_db()
    vector_store = InMemoryVectorStore()
    service = KnowledgeIngestionService(db, vector_store)

    # 创建足够长的文本以确保分块结果不为空
    text_content = """会议主题：项目进展讨论。

参会人员：张三、李四、王五、赵六。

主要议题：

1. 数据标注进度
目前数据标注工作已经完成了80%的进度。其中，训练集标注完成95%，验证集标注完成85%，测试集标注完成70%。
主要的困难在于部分数据的标注质量需要进一步提升，特别是边界情况的处理。
建议增加标注质量检查的频率，并建立标注质量评估标准。

2. 模型训练计划
模型训练计划分为三个阶段：
第一阶段：使用现有数据进行基线模型训练，预计需要2周时间。
第二阶段：使用增强数据进行模型微调，预计需要3周时间。
第三阶段：进行模型评估和优化，预计需要1周时间。
总计需要6周时间完成整个训练流程。

3. 风险评估
主要风险包括：
- 数据标注质量不达标，可能导致模型性能下降
- 训练时间可能超出预期，需要提前准备计算资源
- 模型泛化能力不足，需要增加数据多样性

4. 下一步计划
- 完成剩余20%的数据标注工作
- 启动基线模型训练
- 建立模型评估指标体系
- 准备模型部署环境"""

    # Mock embedding_client
    with patch("app.services.vector_index_service._get_embedding_client") as mock_client:
        mock_client.embed_batch.return_value = [
            [0.1, 0.2, 0.3],
            [0.4, 0.5, 0.6],
            [0.7, 0.8, 0.9],
        ]

        # 第一次入库
        result1 = service.ingest(
            workspace_id="default",
            source_type="meeting_note",
            title="测试会议纪要",
            text_content=text_content,
        )

        assert result1["index_status"] == "indexed"
        source_id = result1["source_id"]

        # 重新索引
        result2 = service.reindex(source_id)

    assert result2["index_status"] == "indexed"
    assert result2["source_id"] == source_id
    assert result2["version_id"] != result1["version_id"]  # 新版本

    db.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
