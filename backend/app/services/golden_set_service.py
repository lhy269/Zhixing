"""
Golden Set Service

加载人工标注的 golden set，根据条件匹配（section + keyword）定位运行时 chunks。
优先使用 manual_golden_set.json，回退到 golden_chunks.json。
"""

import os
import json
import logging
from typing import List, Dict, Any, Set, Optional

logger = logging.getLogger(__name__)


def _match_condition(chunk: Dict[str, Any], condition: Dict[str, Any]) -> bool:
    """检查单个 chunk 是否匹配一个标注条件。"""
    section_title = (chunk.get("section_title") or "").lower()
    chunk_text = (chunk.get("text") or "").lower()

    # 检查 section 关键词
    section_kw = [kw.lower() for kw in condition.get("section_contains", [])]
    if section_kw and not any(kw in section_title for kw in section_kw):
        return False

    # 检查 content 关键词。默认任一关键词命中即可；人工标注可以用
    # min_keyword_hits 收紧条件，避免宽泛词把大量 chunk 标成 relevant。
    content_kw = [kw.lower() for kw in condition.get("content_keywords", [])]
    if content_kw:
        hit_count = sum(1 for kw in content_kw if kw in chunk_text)
        min_hits = int(condition.get("min_keyword_hits", 1))
        if hit_count < min_hits:
            return False

    return True


def match_golden_set(
    golden_cases: List[Dict[str, Any]],
    chunks: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    将 golden set 的 conditions 匹配到实际 chunks，生成带 relevant_chunk_ids 的标注。

    Args:
        golden_cases: manual_golden_set.json 中的 cases 列表
        chunks: 运行时 chunk 列表 [{"chunk_id", "chunk_index", "text", "section_title", ...}]

    Returns:
        每个 case 包含 resolved relevant_chunk_ids
    """
    resolved = []

    for case in golden_cases:
        case_id = case.get("case_id", "")
        conditions = case.get("relevant_conditions", [])
        expect_no_answer = case.get("expect_no_answer", False)

        if expect_no_answer:
            resolved.append({
                "case_id": case_id,
                "question": case.get("question_en", case.get("question_cn", "")),
                "relevant_chunk_ids": [],
                "expect_no_answer": True,
            })
            continue

        relevant_ids: Set[str] = set()
        match_log: List[str] = []

        for cond in conditions:
            cond_note = cond.get("_note", "")
            min_chunks = cond.get("min_chunks", 1)
            cond_matches = 0

            for chunk in chunks:
                if _match_condition(chunk, cond):
                    chunk_id = chunk.get("chunk_id", "")
                    if chunk_id:
                        relevant_ids.add(chunk_id)
                        cond_matches += 1

            if cond_matches >= min_chunks:
                match_log.append(f"  ✅ {cond_note}: {cond_matches} chunks matched")
            else:
                match_log.append(f"  ⚠️ {cond_note}: only {cond_matches}/{min_chunks} matched")

        logger.debug(f"{case_id}: matched {len(relevant_ids)} relevant chunks\n" + "\n".join(match_log))

        resolved.append({
            "case_id": case_id,
            "question": case.get("question_en", case.get("question_cn", "")),
            "question_cn": case.get("question_cn", ""),
            "relevant_chunk_ids": list(relevant_ids),
            "expect_no_answer": False,
        })

    return resolved


def load_golden_set() -> List[Dict[str, Any]]:
    """
    加载 golden set。优先 manual_golden_set.json → golden_chunks.json → None。
    返回 cases 列表（不含 resolved chunk_ids，需调用 match_golden_set 解析）。
    """
    eval_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "eval"
    )

    # 1. 优先人工标注版本
    manual_path = os.path.join(eval_dir, "manual_golden_set.json")
    if os.path.exists(manual_path):
        with open(manual_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        logger.info(f"Loaded manual golden set: {len(data.get('cases', []))} cases")
        return data.get("cases", [])

    # 2. 回退到半自动版本
    auto_path = os.path.join(eval_dir, "golden_chunks.json")
    if os.path.exists(auto_path):
        with open(auto_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        logger.warning("Using semi-automated golden_chunks.json (lower quality)")
        return data.get("cases", [])

    logger.warning("No golden set found")
    return []


def resolve_golden_set(chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    一键加载 + 解析 golden set。

    Args:
        chunks: 运行时 chunk 列表

    Returns:
        resolved cases 列表
    """
    cases = load_golden_set()
    if not cases:
        # 最终回退：半自动标注
        logger.warning("Falling back to semi-automated annotation (last resort)")
        try:
            from scripts.eval_recall import semi_automated_annotation
            return semi_automated_annotation(chunks)
        except Exception:
            return []

    # 检查是否为 manual golden set（有 conditions 字段）还是旧的（已有 chunk_ids）
    has_conditions = any("relevant_conditions" in c for c in cases)
    if has_conditions:
        return match_golden_set(cases, chunks)
    else:
        # 旧格式：直接返回（已有 relevant_chunk_ids）
        return cases
