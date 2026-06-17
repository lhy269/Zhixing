"""
Context Packing Service

将 retrieved child chunks 通过 parent_chunk_id 展开为 section 级上下文，
去重后用 token budget 控制最终输入 LLM 的 context 长度。
"""

import logging
from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session

from ..repositories.knowledge_chunk_repo import KnowledgeChunkRepository

logger = logging.getLogger(__name__)

# 默认 token budget（字符数近似，按 ~4 字符/token）
DEFAULT_CONTEXT_CHAR_BUDGET = 8000


class ContextPackingService:
    """
    将 retrieved chunks 展开为完整的 section context。

    工作流：
    1. 对每个 retrieved child chunk 查找 parent_chunk_id
    2. 取 parent section 的完整文本
    3. 去重（同一 parent 只取一次）
    4. 按 token budget 裁切（优先保留高分 chunk 的 parent）
    """

    def __init__(self, db: Session):
        self.chunk_repo = KnowledgeChunkRepository(db)

    def expand_and_pack(
        self,
        retrieved_items: List[Dict[str, Any]],
        max_chars: int = DEFAULT_CONTEXT_CHAR_BUDGET,
        include_child_text: bool = True,
    ) -> Dict[str, Any]:
        """
        将检索结果展开为 parent context。

        Args:
            retrieved_items: 检索到的 chunk 列表（需含 chunk_id + score）
            max_chars: 最大字符数 budget
            include_child_text: 是否在找不到 parent 时保留 child text

        Returns:
            {
                "packed_text": str,
                "total_chars": int,
                "sections_used": int,
                "items_used": int,
                "truncated": bool,
            }
        """
        if not retrieved_items:
            return {
                "packed_text": "",
                "total_chars": 0,
                "sections_used": 0,
                "items_used": 0,
                "truncated": False,
            }

        # 1. 按 score 降序排列
        sorted_items = sorted(retrieved_items, key=lambda x: x.get("score", 0), reverse=True)

        # 2. 收集 parent chunk IDs（去重）
        seen_parents = set()
        section_texts = []  # [(source_title, section_title, text)]
        total_chars = 0
        items_used = 0

        for item in sorted_items:
            chunk_id = item.get("chunk_id", "")
            if not chunk_id:
                # 没有 chunk_id 的直接用 text
                text = item.get("text", "")
                if text and total_chars + len(text) <= max_chars:
                    section_texts.append(("", item.get("section_title", ""), text))
                    total_chars += len(text)
                    items_used += 1
                continue

            # 查找 DB chunk → 取 parent
            chunk = self.chunk_repo.get_by_id(chunk_id)
            if not chunk:
                # chunk 不存在，降级用 item 的 text
                text = item.get("text", "")
                if text and total_chars + len(text) <= max_chars:
                    section_texts.append(("", item.get("section_title", ""), text))
                    total_chars += len(text)
                    items_used += 1
                continue

            parent_id = chunk.parent_chunk_id

            if parent_id:
                # 已有 parent → 尝试展开为 section 全文
                if parent_id not in seen_parents:
                    seen_parents.add(parent_id)
                    parent_chunk = self.chunk_repo.get_by_id(parent_id)
                    if parent_chunk:
                        parent_text = parent_chunk.text or ""
                        if total_chars + len(parent_text) <= max_chars:
                            section_texts.append((
                                "",
                                parent_chunk.section_title or item.get("section_title", ""),
                                parent_text,
                            ))
                            total_chars += len(parent_text)
                            items_used += 1
                # parent 已处理（无论是否成功加入）→ 跳过 child fallback
                continue

            # 无 parent → 用 child 自身
            if chunk_id not in seen_parents and include_child_text:
                seen_parents.add(chunk_id)
                child_text = chunk.text or item.get("text", "")
                if total_chars + len(child_text) <= max_chars:
                    section_texts.append((
                        "",
                        chunk.section_title or item.get("section_title", ""),
                        child_text,
                    ))
                    total_chars += len(child_text)
                    items_used += 1

            if total_chars >= max_chars:
                break

        # 3. 组装最终文本
        parts = []
        for source_title, section_title, text in section_texts:
            header = section_title if section_title else "Context"
            parts.append(f"## {header}\n\n{text}")

        packed_text = "\n\n".join(parts)
        truncated = total_chars >= max_chars and items_used < len(sorted_items)

        logger.debug(
            f"Context packing: {len(retrieved_items)} items → "
            f"{items_used} used, {len(seen_parents)} unique sections, "
            f"{total_chars} chars, truncated={truncated}"
        )

        return {
            "packed_text": packed_text[:max_chars],  # 安全裁切
            "total_chars": min(total_chars, max_chars),
            "sections_used": len(seen_parents),
            "items_used": items_used,
            "truncated": truncated,
        }
