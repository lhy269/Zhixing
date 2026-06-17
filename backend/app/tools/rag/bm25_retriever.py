"""
BM25 Retriever

基于 rank_bm25 实现关键词检索，解决 dense embedding 对术语、缩写、
方法名、实验指标不敏感的问题。

索引在运行时从数据库 chunks 构建，第一版不做持久化。
"""

import logging
from typing import List, Dict, Any, Optional

from rank_bm25 import BM25Okapi

from ..base import BaseTool, ToolResult

logger = logging.getLogger(__name__)


def _tokenize(text: str) -> List[str]:
    """简单分词：lowercase + 按空白/标点切分。"""
    import re
    text = text.lower()
    # 保留中文字符和英文字母数字，其余作为分隔
    tokens = re.findall(r'[一-鿿]|[a-z0-9]+', text)
    return tokens


class BM25RetrieverTool(BaseTool):
    """BM25 关键词检索工具"""

    name = "bm25_retriever"
    description = "基于 BM25 关键词匹配检索相关 chunks，适合术语、缩写、方法名等精确匹配"
    parameters = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "查询文本",
            },
            "chunks": {
                "type": "array",
                "description": "chunk 列表，每项含 chunk_id、text、page_start、section_title",
                "items": {"type": "object"},
            },
            "top_n": {
                "type": "integer",
                "description": "返回数量，默认 30",
            },
        },
        "required": ["query", "chunks"],
    }

    def __init__(self):
        super().__init__()

    def execute(
        self,
        query: str,
        chunks: List[Dict[str, Any]],
        top_n: int = 30,
    ) -> ToolResult:
        """
        执行 BM25 关键词检索。

        Args:
            query: 查询文本
            chunks: chunk 列表，每项需含 chunk_id、text
            top_n: 返回数量

        Returns:
            ToolResult: 检索结果
        """
        try:
            if not chunks:
                return ToolResult(
                    success=True,
                    data={"results": [], "total": 0, "source": "bm25"},
                    tool_name=self.name,
                )

            # 构建 BM25 索引
            corpus_texts = [chunk.get("text", "") for chunk in chunks]
            tokenized_corpus = [_tokenize(text) for text in corpus_texts]
            bm25 = BM25Okapi(tokenized_corpus)

            # 查询
            tokenized_query = _tokenize(query)
            scores = bm25.get_scores(tokenized_query)

            # 按分数排序，取 top_n
            indexed_scores = list(enumerate(scores))
            indexed_scores.sort(key=lambda x: x[1], reverse=True)

            results = []
            for idx, score in indexed_scores[:top_n]:
                if score <= 0:
                    continue
                chunk = chunks[idx]
                results.append({
                    "chunk_id": chunk.get("chunk_id", ""),
                    "score": float(score),
                    "source": "bm25",
                    "text": chunk.get("text", ""),
                    "page_start": chunk.get("page_start"),
                    "section_title": chunk.get("section_title", ""),
                })

            logger.debug(f"BM25 检索完成: query='{query[:50]}', results={len(results)}")

            return ToolResult(
                success=True,
                data={
                    "results": results,
                    "total": len(results),
                    "source": "bm25",
                },
                tool_name=self.name,
            )

        except Exception as e:
            logger.error(f"BM25 检索失败: {e}")
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )


# 创建全局实例
bm25_retriever_tool = BM25RetrieverTool()
