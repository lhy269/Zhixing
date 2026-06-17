"""
Wiki Extraction Service

从知识源 chunks 中提取结构化信息并生成 Wiki 页面。
MVP 先规则抽取，LLM refine 可选。
"""

import re
import logging
from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session

from ..services.knowledge_retrieval_service import KnowledgeRetrievalService
from ..services.wiki_service import WikiRefreshService

logger = logging.getLogger(__name__)


def _get_llm_client():
    """延迟导入 llm_client，避免模块级别初始化。"""
    from ..core.llm import llm_client
    return llm_client

# Wiki 页面类型对应的检索查询
PAGE_TYPE_QUERIES = {
    "risk_register": "风险 问题 隐患 延期 阻塞",
    "decision_log": "决定 决策 结论 确认 批准",
    "action_items": "负责人 截止时间 完成 待办 行动",
    "glossary": "术语 定义 概念 名词",
    "insights": "发现 洞察 趋势 分析 结论",
}

# 规则抽取的关键词模式
RULE_PATTERNS = {
    "risk_register": {
        "item_type": "risk",
        "patterns": [
            r"风险[：:](.+)",
            r"问题[：:](.+)",
            r"隐患[：:](.+)",
            r"延期[：:](.+)",
            r"阻塞[：:](.+)",
            r"可能存在(.+)",
            r"需要注意(.+)",
        ],
        "title_pattern": r"(.{5,30})",
    },
    "decision_log": {
        "item_type": "decision",
        "patterns": [
            r"决定[：:](.+)",
            r"决策[：:](.+)",
            r"结论[：:](.+)",
            r"确认[：:](.+)",
            r"批准[：:](.+)",
            r"同意(.+)",
            r"通过(.+)",
        ],
        "title_pattern": r"(.{5,30})",
    },
    "action_items": {
        "item_type": "action_item",
        "patterns": [
            r"负责人[：:](.+)",
            r"截止时间[：:](.+)",
            r"待办[：:](.+)",
            r"行动项[：:](.+)",
            r"需要完成(.+)",
            r"负责(.+)",
        ],
        "title_pattern": r"(.{5,30})",
    },
}

# LLM 提取 Prompt 模板
EXTRACTION_PROMPT_TEMPLATE = """请从以下文档内容中提取结构化信息，用于生成 Wiki 页面。

## 文档类型

{doc_type}

## 文档内容

{content}

## 提取要求

请提取以下结构化信息，以 JSON 格式返回：

```json
{{
    "items": [
        {{
            "item_type": "risk/decision/action_item/term/insight",
            "title": "简洁的标题",
            "content": "详细内容",
            "status": "active/pending/resolved",
            "priority": "high/medium/low (仅用于 risk 和 action_item)"
        }}
    ]
}}
```

请直接返回 JSON，不要添加其他说明。"""


class WikiExtractionService:
    """从知识源 chunks 中提取结构化信息并生成 Wiki 页面。"""

    def __init__(self, db: Session, vector_store=None):
        """
        初始化 Wiki 提取服务。

        Args:
            db: 数据库会话
            vector_store: VectorStore 实现
        """
        self.db = db

        # 如果未提供 vector_store，使用工厂获取共享实例
        if vector_store is None:
            from ..core.vector_store_factory import get_vector_store
            vector_store = get_vector_store()

        self.retrieval_service = KnowledgeRetrievalService(vector_store, db)
        self.wiki_refresh_service = WikiRefreshService(db)

    def extract_and_update(
        self,
        workspace_id: str,
        page_type: str,
        page_title: str,
        source_ids: Optional[List[str]] = None,
        top_k: int = 20,
        use_llm: bool = False,
    ) -> Dict[str, Any]:
        """
        从知识源提取结构化信息并更新 Wiki 页面。

        默认使用规则抽取，use_llm=True 时额外使用 LLM refine。

        Args:
            workspace_id: 工作区 ID
            page_type: 页面类型（risk_register/decision_log/action_items/glossary/insights）
            page_title: 页面标题
            source_ids: 限定知识源 ID 列表（可选）
            top_k: 检索数量
            use_llm: 是否使用 LLM 进一步提取（默认 False）

        Returns:
            {
                "page": WikiPage,
                "items": list[WikiItem],
                "evidence_pack": dict,
            }
        """
        logger.info(f"开始 Wiki 提取: workspace={workspace_id}, type={page_type}")

        # 1. 获取检索查询
        query = PAGE_TYPE_QUERIES.get(page_type, page_type)

        # 2. 检索相关 chunks
        try:
            evidence_pack = self.retrieval_service.retrieve(
                query=query,
                workspace_id=workspace_id,
                source_ids=source_ids,
                top_k=top_k,
            )
        except Exception as e:
            logger.error(f"检索失败: {e}")
            return {
                "page": None,
                "items": [],
                "evidence_pack": {},
                "error": f"检索失败: {str(e)}",
            }

        items = evidence_pack.get("items", [])
        if not items:
            logger.warning("未检索到相关证据")
            return {
                "page": None,
                "items": [],
                "evidence_pack": evidence_pack,
                "error": "未检索到相关证据",
            }

        # 3. 规则抽取（主路径）
        extracted_items = self._rule_extract(items, page_type)
        logger.info(f"规则抽取到 {len(extracted_items)} 个 Wiki 项")

        # 4. LLM refine（可选）
        if use_llm and not extracted_items:
            logger.info("规则抽取结果为空，尝试 LLM 抽取")
            llm_items = self._llm_extract(items, page_type)
            if llm_items:
                extracted_items = llm_items
                logger.info(f"LLM 抽取到 {len(extracted_items)} 个 Wiki 项")

        if not extracted_items:
            logger.warning("未抽取到 Wiki 项")
            return {
                "page": None,
                "items": [],
                "evidence_pack": evidence_pack,
                "error": "未抽取到 Wiki 项",
            }

        # 5. 更新 Wiki 页面
        try:
            result = self.wiki_refresh_service.upsert_page_items(
                workspace_id=workspace_id,
                page_type=page_type,
                page_title=page_title,
                items=extracted_items,
                evidence_pack=evidence_pack,
            )
        except Exception as e:
            logger.error(f"Wiki 更新失败: {e}")
            return {
                "page": None,
                "items": [],
                "evidence_pack": evidence_pack,
                "error": f"Wiki 更新失败: {str(e)}",
            }

        return {
            "page": result.get("page"),
            "items": result.get("items", []),
            "evidence_pack": evidence_pack,
        }

    def _rule_extract(
        self, evidence_items: List[Dict[str, Any]], page_type: str
    ) -> List[Dict[str, Any]]:
        """
        规则抽取：基于关键词模式从证据中提取 Wiki 项。

        Args:
            evidence_items: 证据列表
            page_type: 页面类型

        Returns:
            Wiki 项列表
        """
        if page_type not in RULE_PATTERNS:
            # 对于 glossary 和 insights，规则抽取不适用
            return []

        config = RULE_PATTERNS[page_type]
        item_type = config["item_type"]
        patterns = config["patterns"]

        wiki_items = []

        for evidence in evidence_items:
            text = evidence.get("text", "")
            evidence_id = evidence.get("evidence_id", "")
            source_id = evidence.get("source_id", "")
            chunk_id = evidence.get("chunk_id", "")

            for pattern in patterns:
                matches = re.findall(pattern, text, re.IGNORECASE)
                for match in matches:
                    # 提取标题和内容
                    title = match.strip()[:50]
                    if len(title) < 5:
                        continue

                    wiki_items.append({
                        "item_type": item_type,
                        "title": title,
                        "content": text[:500],
                        "status": "active",
                        "evidence_ids": [evidence_id] if evidence_id else [],
                        "source_ids": [source_id] if source_id else [],
                        "chunk_ids": [chunk_id] if chunk_id else [],
                    })

        # 去重（按标题）
        seen_titles = set()
        unique_items = []
        for item in wiki_items:
            if item["title"] not in seen_titles:
                seen_titles.add(item["title"])
                unique_items.append(item)

        return unique_items

    def _llm_extract(
        self, evidence_items: List[Dict[str, Any]], page_type: str
    ) -> List[Dict[str, Any]]:
        """
        LLM 抽取：使用 LLM 从证据中提取 Wiki 项。

        Args:
            evidence_items: 证据列表
            page_type: 页面类型

        Returns:
            Wiki 项列表
        """
        content = self._format_evidence(evidence_items)
        prompt = EXTRACTION_PROMPT_TEMPLATE.format(
            doc_type=page_type,
            content=content,
        )

        try:
            response = _get_llm_client().chat(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=3000,
                temperature=0.3,
            )
            return self._parse_llm_result(response, evidence_items)
        except Exception as e:
            logger.error(f"LLM 抽取失败: {e}")
            return []

    def _parse_llm_result(
        self, response: str, evidence_items: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """解析 LLM 抽取结果，关联 evidence_ids。"""
        import json

        json_match = re.search(r'\{[\s\S]*\}', response)
        if not json_match:
            return []

        try:
            data = json.loads(json_match.group())
            items = data.get("items", [])

            # 构建 evidence_id 映射
            evidence_ids = [e.get("evidence_id", "") for e in evidence_items]
            source_ids = list(set(e.get("source_id", "") for e in evidence_items))
            chunk_ids = [e.get("chunk_id", "") for e in evidence_items]

            wiki_items = []
            for item in items:
                wiki_items.append({
                    "item_type": item.get("item_type", "insight"),
                    "title": item.get("title", ""),
                    "content": item.get("content", ""),
                    "status": item.get("status", "active"),
                    "evidence_ids": evidence_ids[:3],  # 关联前 3 个证据
                    "source_ids": source_ids[:3],
                    "chunk_ids": chunk_ids[:3],
                })

            return wiki_items

        except json.JSONDecodeError as e:
            logger.warning(f"JSON 解析失败: {e}")
            return []

    def _format_evidence(self, items: List[Dict[str, Any]]) -> str:
        """格式化证据为文本。"""
        parts = []
        for i, item in enumerate(items):
            evidence_id = item.get("evidence_id", f"E{i+1}")
            text = item.get("text", "")
            source_title = item.get("source_title", "")
            section_title = item.get("section_title", "")

            desc = f"[{evidence_id}]"
            if source_title:
                desc += f" {source_title}"
            if section_title:
                desc += f" - {section_title}"
            desc += f"\n{text}"

            parts.append(desc)

        return "\n\n".join(parts)
