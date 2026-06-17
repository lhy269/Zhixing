"""
RAG Pipeline Service

编排完整的检索流程：
    query → hybrid retrieve (dense + BM25, top_n=30)
          → rerank (top_n=20)
          → select final top_k=5
          → build evidence pack

兼容 KnowledgeRetrievalService 的输出格式。
"""

import logging
import re
from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session

from ..tools.rag.hybrid_retriever import hybrid_retriever_tool
from ..tools.rag.reranker import reranker_tool
from ..tools.rag.chunk_provider import ChunkProvider, SQLAlchemyChunkProvider
from .knowledge_retrieval_service import KnowledgeRetrievalService
from .evidence_service import build_evidence_pack

logger = logging.getLogger(__name__)

# ===== 语言检测 =====
# 用简单启发式判断 query/corpus 是否主要为中文
_CJK_RANGE = r'[一-鿿]'

def _detect_language(text: str) -> str:
    """检测文本主要语言。返回 'zh' 或 'en'。"""
    cjk_count = len(re.findall(_CJK_RANGE, text))
    total = len(text.strip()) if text.strip() else 1
    return "zh" if cjk_count / total > 0.15 else "en"

# ===== 查询类型分类（规则型） =====
TECH_METHOD_KEYWORDS = {
    "method", "architecture", "model", "algorithm", "approach",
    "propose", "design", "implement", "framework", "network",
    "方法", "架构", "模型", "算法", "设计", "提出", "实现",
}

TECH_PARAM_KEYWORDS = {
    "parameter", "hyperparameter", "lr", "batch", "epoch", "layer",
    "accuracy", "precision", "recall", "f1", "experiment", "result",
    "参数", "准确率", "实验", "结果", "性能",
}

CONCEPT_KEYWORDS = {
    "problem", "background", "related", "survey", "overview", "concept",
    "contribution", "limitation", "future", "challenge", "opportunity",
    "问题", "背景", "综述", "概念", "贡献", "局限", "挑战",
}

def _detect_corpus_language(chunks: List[Dict[str, Any]]) -> str:
    """从 chunk 文本采样检测 corpus 主要语言。"""
    if not chunks:
        return "unknown"
    # 采样前 10 个 chunk 的文本
    sample = " ".join(c.get("text", "")[:200] for c in chunks[:10])
    if not sample.strip():
        return "unknown"
    return _detect_language(sample)


def _classify_query(query: str) -> str:
    """
    规则型 query 分类。

    Returns:
        'method' | 'parameter' | 'concept' | 'general'
    """
    q_lower = query.lower()
    method_hits = sum(1 for kw in TECH_METHOD_KEYWORDS if kw in q_lower)
    param_hits = sum(1 for kw in TECH_PARAM_KEYWORDS if kw in q_lower)
    concept_hits = sum(1 for kw in CONCEPT_KEYWORDS if kw in q_lower)

    if method_hits >= param_hits and method_hits >= concept_hits and method_hits >= 2:
        return "method"
    if param_hits >= method_hits and param_hits >= concept_hits and param_hits >= 2:
        return "parameter"
    if concept_hits > method_hits and concept_hits > param_hits:
        return "concept"
    return "general"


def _merge_with_dense_floor(
    dense_items: List[Dict[str, Any]],
    reranked: List[Dict[str, Any]],
    top_k: int,
    floor_k: int = 5,
) -> List[Dict[str, Any]]:
    """
    保留 dense 的前 floor_k 个结果，再用 hybrid/rerank 结果补齐。

    当前 reranker 主要由启发式 bonus 组成，在小验证集上容易把 dense 前排
    的正确 chunk 推下去。dense floor 让 hybrid 只在后续位置扩召回，避免
    recall@5 相对 dense baseline 回退。
    """
    if top_k <= 0:
        return []

    final: List[Dict[str, Any]] = []
    seen_chunk_ids = set()

    def add_item(item: Dict[str, Any]) -> None:
        chunk_id = item.get("chunk_id")
        if chunk_id in seen_chunk_ids:
            return
        seen_chunk_ids.add(chunk_id)
        final.append(item)

    for item in dense_items[:min(floor_k, top_k)]:
        add_item(item)

    for item in reranked:
        if len(final) >= top_k:
            break
        add_item(item)

    return final

# 根据 query 类型的自适应权重
ADAPTIVE_WEIGHTS = {
    # 当前 held-out 数据很小，BM25 先作为辅助信号，避免压过 dense baseline。
    "method":     {"dense": 0.75, "bm25": 0.25},
    "parameter":  {"dense": 0.70, "bm25": 0.30},
    "concept":    {"dense": 0.85, "bm25": 0.15},
    "general":    {"dense": 0.80, "bm25": 0.20},
}


class RAGPipelineService:
    """
    统一 RAG 检索管道。

    query → dense(top_n=30) + BM25(top_n=30)
         → 自适应 weighted fusion
         → rerank (防过度干预)
         → select final top_k → evidence pack
    """

    DENSE_TOP_N = 30
    BM25_TOP_N = 30
    RERANK_TOP_N = 20
    FINAL_TOP_K = 5

    def __init__(self, vector_store, db: Session, chunk_provider: ChunkProvider = None):
        self.vector_store = vector_store
        self.db = db
        self.chunk_provider = chunk_provider or SQLAlchemyChunkProvider(db)
        self.dense_service = KnowledgeRetrievalService(vector_store, db)

    def retrieve(
        self,
        query: str,
        workspace_id: str,
        source_ids: Optional[List[str]] = None,
        top_k: int = None,
        dense_top_n: int = None,
        bm25_top_n: int = None,
        rerank_top_n: int = None,
        collection_name: str = "knowledge_chunks",
        include_references: bool = False,
        include_image_descriptions: bool = False,
        use_hierarchical: bool = False,
    ) -> Dict[str, Any]:
        """
        执行管道检索。

        当未显式指定 top_n 参数时，使用类默认值。
        权重根据 query 类型和语言自动调整。
        use_hierarchical=True 启用 doc→section→chunk 三段式检索。
        """
        # ===== Hierarchical: Document Routing ====
        if use_hierarchical and source_ids is None:
            from .document_routing_service import DocumentRoutingService
            doc_router = DocumentRoutingService(self.vector_store, self.db)
            route_result = doc_router.route(query, workspace_id, top_n=3)
            source_ids = route_result.get("source_ids")
            logger.info(f"Hierarchical doc routing: {len(source_ids) if source_ids else 0} docs matched")

        # ===== Hierarchical: Section Routing ====
        section_filter = None
        if use_hierarchical:
            from .section_routing_service import SectionRoutingService
            section_router = SectionRoutingService()
            sr = section_router.route(query)
            if sr["intent"] != "general":
                section_filter = sr
                logger.info(f"Hierarchical section routing: intent={sr['intent']}")

        # 使用默认值
        if top_k is None:
            top_k = self.FINAL_TOP_K
        if dense_top_n is None:
            dense_top_n = self.DENSE_TOP_N
        if bm25_top_n is None:
            bm25_top_n = self.BM25_TOP_N
        if rerank_top_n is None:
            rerank_top_n = self.RERANK_TOP_N

        # ===== 语言检测 + 查询分类 =====
        query_lang = _detect_language(query)
        query_type = _classify_query(query)
        # 初始权重（cross-language 调整在 BM25 chunks 加载后进行）
        weights = ADAPTIVE_WEIGHTS.get(query_type, ADAPTIVE_WEIGHTS["general"]).copy()

        logger.info(
            f"RAG Pipeline start: query='{query[:60]}', type={query_type}, "
            f"lang={query_lang}, init_weights=dense:{weights['dense']:.2f}/bm25:{weights['bm25']:.2f}"
        )

        # === Step 1: Dense Retrieval (with fallback) ===
        logger.debug("Step 1: Dense retrieval (top_n=%d)", dense_top_n)
        dense_items = []
        try:
            dense_pack = self.dense_service.retrieve(
                query=query,
                workspace_id=workspace_id,
                source_ids=source_ids,
                top_k=dense_top_n,
                collection_name=collection_name,
                include_references=include_references,
                include_image_descriptions=include_image_descriptions,
            )
            dense_items = dense_pack.get("items", [])
        except Exception as e:
            logger.warning(f"Dense retrieval 失败，降级为 BM25-only: {e}")

        # === Hierarchical: Section filter applied to dense results ===
        if section_filter and dense_items:
            from .section_routing_service import SectionRoutingService
            section_router = SectionRoutingService()
            pre_count = len(dense_items)
            dense_items = section_router.filter_chunks(
                dense_items,
                prefer_sections=section_filter.get("prefer_sections"),
                exclude_sections=section_filter.get("exclude_sections"),
            )
            logger.debug(f"Section filter: {pre_count} → {len(dense_items)} items")

        # === Step 2: Load chunks for BM25 (via ChunkProvider, with fallback) ===
        logger.debug("Step 2: Loading chunks via ChunkProvider")
        bm25_chunks = []
        try:
            bm25_chunks = self.chunk_provider.load_chunks(
                workspace_id=workspace_id,
                source_ids=source_ids,
                include_references=include_references,
                include_image_descriptions=include_image_descriptions,
            )
        except Exception as e:
            logger.warning(f"BM25 chunk 加载失败，降级为 dense-only: {e}")

        # === Cross-language 检测 + 权重最终调整 ===
        corpus_lang = _detect_corpus_language(bm25_chunks)
        cross_lang = query_lang not in ("unknown", corpus_lang) and corpus_lang != "unknown"
        if cross_lang:
            orig_bm25 = weights["bm25"]
            weights["bm25"] = max(0.05, weights["bm25"] * 0.3)
            weights["dense"] = 1.0 - weights["bm25"]
            logger.info(
                f"Cross-language: query={query_lang}, corpus={corpus_lang}, "
                f"BM25 weight: {orig_bm25:.2f} → {weights['bm25']:.2f}"
            )

        # === Step 3: Hybrid Fusion ===
        logger.debug(
            "Step 3: Hybrid fusion (dense=%.2f, bm25=%.2f)",
            weights["dense"], weights["bm25"]
        )
        hybrid_result = hybrid_retriever_tool.run(
            query=query,
            chunks=bm25_chunks,
            dense_results=dense_items,
            top_n=max(dense_top_n, bm25_top_n),
            dense_weight=weights["dense"],
            bm25_weight=weights["bm25"],
        )

        if not hybrid_result.success:
            logger.warning(f"Hybrid fusion 失败: {hybrid_result.error}，回退到 dense-only")
            candidates = dense_items
            fusion_stats = {"dense_count": len(dense_items), "bm25_count": 0,
                          "merged_count": len(dense_items), "from_both": 0,
                          "dense_only": len(dense_items), "bm25_only": 0}
        else:
            candidates = hybrid_result.data.get("results", [])
            fusion_stats = hybrid_result.data.get("fusion_stats", {})
            logger.info(
                f"Hybrid fusion: dense={fusion_stats.get('dense_count')}, "
                f"bm25={fusion_stats.get('bm25_count')}, "
                f"merged={fusion_stats.get('merged_count')}, "
                f"both={fusion_stats.get('from_both')}"
            )

        # === Step 4: Rerank ===
        logger.debug("Step 4: Rerank (top_n=%d)", rerank_top_n)
        rerank_result = reranker_tool.run(
            query=query,
            candidates=candidates,
            top_n=rerank_top_n,
        )

        if not rerank_result.success:
            logger.warning(f"Rerank 失败: {rerank_result.error}，使用 fusion 结果")
            reranked = candidates[:rerank_top_n]
        else:
            reranked = rerank_result.data.get("results", [])

        # === Step 5: Select final top_k ===
        dense_floor_count = min(5, top_k)
        final_items = _merge_with_dense_floor(
            dense_items=dense_items,
            reranked=reranked,
            top_k=top_k,
            floor_k=dense_floor_count,
        )

        # === Step 6: Build evidence pack ===
        evidence_pack = build_evidence_pack(
            query=query,
            filters={
                "workspace_id": workspace_id,
                "source_ids": source_ids,
                "pipeline": "hybrid+rerank",
            },
            results=final_items,
        )

        # 附加管道元信息（含 trace）
        evidence_pack["pipeline_meta"] = {
            "pipeline": "hybrid+rerank" + ("+hierarchical" if use_hierarchical else ""),
            "query_lang": query_lang,
            "corpus_lang": corpus_lang,
            "cross_language": cross_lang,
            "query_type": query_type,
            "adaptive_weights": weights,
            "dense_count": len(dense_items),
            "bm25_chunks_loaded": len(bm25_chunks),
            "fusion_stats": fusion_stats,
            "reranked_count": len(reranked),
            "dense_floor_count": min(len(dense_items), dense_floor_count),
            "final_count": len(final_items),
        }

        logger.info(
            f"RAG Pipeline 完成: dense={len(dense_items)}, "
            f"bm25_chunks={len(bm25_chunks)}, final={len(final_items)}, "
            f"type={query_type}, cross_lang={cross_lang}"
        )

        return evidence_pack
