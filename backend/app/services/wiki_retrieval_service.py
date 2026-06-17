"""
Wiki Retrieval Service

从 Wiki 页面检索知识项。
"""

import logging
from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session

from ..repositories.wiki_repo import WikiPageRepository, WikiItemRepository

logger = logging.getLogger(__name__)


class WikiRetrievalService:
    """从 Wiki 页面检索结构化知识项。"""

    def __init__(self, db: Session):
        """
        初始化 Wiki 检索服务。

        Args:
            db: 数据库会话
        """
        self.page_repo = WikiPageRepository(db)
        self.item_repo = WikiItemRepository(db)

    def search(
        self,
        workspace_id: str,
        query: Optional[str] = None,
        page_type: Optional[str] = None,
        item_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        搜索 Wiki 页面和条目。

        Args:
            workspace_id: 工作区 ID
            query: 搜索关键词（可选）
            page_type: 页面类型过滤（可选）
            item_type: 条目类型过滤（可选）

        Returns:
            {
                "pages": list[dict],
                "items": list[dict],
                "total": int,
            }
        """
        logger.info(f"搜索 Wiki: workspace={workspace_id}, query='{query}', type={page_type}")

        # 1. 获取页面
        pages = self.page_repo.get_by_workspace(
            workspace_id=workspace_id,
            page_type=page_type,
        )

        pages_data = []
        all_items = []

        for page in pages:
            page_data = {
                "id": page.id,
                "workspace_id": page.workspace_id,
                "page_type": page.page_type,
                "title": page.title,
                "summary": page.summary,
                "status": page.status,
                "metadata_json": page.metadata_json or {},
            }
            pages_data.append(page_data)

            # 2. 获取页面下的条目
            items = self.item_repo.get_by_page(page.id)

            for item in items:
                # 按 item_type 过滤
                if item_type and item.item_type != item_type:
                    continue

                # 按关键词过滤
                if query and not self._matches_query(item, query):
                    continue

                item_data = {
                    "id": item.id,
                    "page_id": item.page_id,
                    "workspace_id": item.workspace_id,
                    "item_type": item.item_type,
                    "title": item.title,
                    "content_json": item.content_json,
                    "source_ids_json": item.source_ids_json or [],
                    "chunk_ids_json": item.chunk_ids_json or [],
                    "confidence": item.confidence,
                    "status": item.status,
                    "notes": item.notes,
                }
                all_items.append(item_data)

        return {
            "pages": pages_data,
            "items": all_items,
            "total": len(all_items),
        }

    def get_page_detail(self, page_id: str) -> Optional[Dict[str, Any]]:
        """
        获取 Wiki 页面详情及其所有条目。

        Args:
            page_id: 页面 ID

        Returns:
            {
                "id": str,
                "workspace_id": str,
                "page_type": str,
                "title": str,
                "summary": str,
                "status": str,
                "metadata_json": dict,
                "items": list[dict],
            }
        """
        page = self.page_repo.get_by_id(page_id)
        if not page:
            return None

        items = self.item_repo.get_by_page(page_id)

        items_data = []
        for item in items:
            items_data.append({
                "id": item.id,
                "page_id": item.page_id,
                "workspace_id": item.workspace_id,
                "item_type": item.item_type,
                "title": item.title,
                "content_json": item.content_json,
                "source_ids_json": item.source_ids_json or [],
                "chunk_ids_json": item.chunk_ids_json or [],
                "confidence": item.confidence,
                "status": item.status,
                "notes": item.notes,
            })

        return {
            "id": page.id,
            "workspace_id": page.workspace_id,
            "page_type": page.page_type,
            "title": page.title,
            "summary": page.summary,
            "status": page.status,
            "metadata_json": page.metadata_json or {},
            "items": items_data,
        }

    def find_items_by_chunk_id(
        self,
        workspace_id: str,
        chunk_id: str,
    ) -> List[Dict[str, Any]]:
        """
        查找引用了指定 chunk 的所有 Wiki 条目。

        Args:
            workspace_id: 工作区 ID
            chunk_id: chunk ID

        Returns:
            list[dict]: 引用了该 chunk 的条目列表
        """
        items = self.item_repo.find_by_chunk_id(workspace_id, chunk_id)

        return [
            {
                "id": item.id,
                "page_id": item.page_id,
                "workspace_id": item.workspace_id,
                "item_type": item.item_type,
                "title": item.title,
                "content_json": item.content_json,
                "source_ids_json": item.source_ids_json or [],
                "chunk_ids_json": item.chunk_ids_json or [],
                "confidence": item.confidence,
                "status": item.status,
            }
            for item in items
        ]

    def _matches_query(self, item, query: str) -> bool:
        """检查条目是否匹配查询关键词。"""
        query_lower = query.lower()

        # 检查标题
        if item.title and query_lower in item.title.lower():
            return True

        # 检查内容
        if item.content_json:
            content_str = str(item.content_json).lower()
            if query_lower in content_str:
                return True

        # 检查笔记
        if item.notes and query_lower in item.notes.lower():
            return True

        return False


# 全局实例
# wiki_retrieval_service = WikiRetrievalService(db)
