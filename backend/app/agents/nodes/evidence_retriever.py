"""
Evidence Retriever Node

包装 RAG pipeline（hybrid + hierarchical），为 workflow 提供统一的检索接口。
"""

import logging
from typing import Dict, Any, List, Optional
from .base import WorkflowNode

logger = logging.getLogger(__name__)


class EvidenceRetrieverNode(WorkflowNode):
    """对 workspace 知识库执行检索并返回 evidence pack。"""

    node_name = "retrieve_evidence"
    step_type = "retrieval"

    def __init__(self, vector_store, db_session_factory=None):
        super().__init__(db_session_factory)
        self._vector_store = vector_store

    def _run(self, agent_run_id, workspace_id, input_data, db_session=None) -> Dict[str, Any]:
        queries = input_data.get("queries", [input_data.get("question", "")])
        source_ids = input_data.get("source_ids")
        top_k = input_data.get("top_k", 10)
        use_hierarchical = input_data.get("use_hierarchical", False)

        if not queries:
            return {"evidence_pack": {"items": [], "total": 0}, "error": "no queries"}

        from ...services.knowledge_retrieval_service import KnowledgeRetrievalService
        svc = KnowledgeRetrievalService(self._vector_store, db_session)

        all_items = []
        pipeline_meta = {}

        for query in queries:
            pack = svc.retrieve(
                query=query,
                workspace_id=workspace_id,
                source_ids=source_ids,
                top_k=top_k,
                use_hybrid=True,
                use_hierarchical=use_hierarchical,
            )
            all_items.extend(pack.get("items", []))
            pipeline_meta = pack.get("pipeline_meta", {})

        # 去重 + 按 score 排序
        seen = set()
        deduped = []
        for item in sorted(all_items, key=lambda x: x.get("score", 0), reverse=True):
            cid = item.get("chunk_id")
            if cid and cid not in seen:
                seen.add(cid)
                deduped.append(item)

        final_items = deduped[:top_k]

        logger.info(
            f"EvidenceRetriever: {len(queries)} queries → "
            f"{len(all_items)} raw → {len(final_items)} deduped"
        )

        return {
            "evidence_pack": {
                "items": final_items,
                "total": len(final_items),
                "query": queries[0],
            },
            "pipeline_meta": pipeline_meta,
            "all_items_count": len(all_items),
            "deduped_count": len(final_items),
        }
