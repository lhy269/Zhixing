"""
Paper Note Extractor

基于论文 chunk 生成结构化笔记。
"""

import json
from typing import Dict, Any, List
from ..base import BaseTool, ToolResult
from ..rag.rag_retriever import rag_retriever_tool
from ...core.config import settings
from ...core.llm import llm_client


class PaperNoteExtractorTool(BaseTool):
    """论文笔记提取工具"""

    name = "paper_note_extractor"
    description = "基于论文 chunk 生成结构化笔记"
    parameters = {
        "type": "object",
        "properties": {
            "paper_id": {
                "type": "string",
                "description": "论文 ID"
            },
            "workspace_goal": {
                "type": "string",
                "description": "工作区目标"
            },
            "chunks": {
                "type": "array",
                "description": "论文 chunks 列表",
                "items": {"type": "object"}
            }
        },
        "required": ["paper_id", "chunks"]
    }

    # 必须提取的字段
    REQUIRED_FIELDS = [
        "problem", "method", "contribution",
        "experiment", "results", "limitations", "relevance"
    ]

    # 字段级检索 query
    FIELD_QUERIES = {
        "problem": "What problem does this paper address? What limitations of existing methods motivate this work?",
        "method": "What method, framework, model, or algorithm does this paper propose? What are the main components?",
        "contribution": "What are the main contributions claimed by this paper?",
        "experiment": "What datasets, experimental settings, baselines, and metrics are used?",
        "results": "What are the main experimental results and quantitative improvements?",
        "limitations": "What limitations, weaknesses, or unresolved issues are discussed?",
    }

    def execute(
        self,
        paper_id: str,
        chunks: List[Dict[str, Any]],
        workspace_goal: str = None,
    ) -> ToolResult:
        """
        执行笔记提取

        Args:
            paper_id: 论文 ID
            chunks: 论文 chunks 列表
            workspace_goal: 工作区目标

        Returns:
            ToolResult: 提取结果
        """
        try:
            if not chunks:
                return ToolResult(
                    success=False,
                    error="No chunks available for this paper",
                    error_type="paper_not_indexed",
                    tool_name=self.name,
                )

            # 构建 chunk_id 映射
            chunk_map = {c["id"]: c["text"] for c in chunks}
            valid_chunk_ids = list(chunk_map.keys())

            # 提取每个字段
            fields = {}
            all_chunk_ids = []

            for field_name, query in self.FIELD_QUERIES.items():
                # 从 chunks 中检索相关内容
                relevant_chunks = self._find_relevant_chunks(query, chunks, top_k=3)
                chunk_texts = [c["text"] for c in relevant_chunks]
                chunk_ids = [c["id"] for c in relevant_chunks]

                # 调用 LLM 生成字段
                field_result = self._extract_field(field_name, query, chunk_texts)
                field_result["evidence_chunk_ids"] = chunk_ids
                fields[field_name] = field_result
                all_chunk_ids.extend(chunk_ids)

            # 提取 relevance
            if workspace_goal:
                relevance_query = f"Given the workspace goal: {workspace_goal}, explain how this paper is relevant."
                relevant_chunks = self._find_relevant_chunks(relevance_query, chunks, top_k=3)
                chunk_texts = [c["text"] for c in relevant_chunks]
                chunk_ids = [c["id"] for c in relevant_chunks]

                relevance_result = self._extract_field("relevance", relevance_query, chunk_texts)
                relevance_result["evidence_chunk_ids"] = chunk_ids
                fields["relevance"] = relevance_result
                all_chunk_ids.extend(chunk_ids)
            else:
                fields["relevance"] = {
                    "summary": "未提供 workspace_goal，暂无法判断与当前工作区的具体相关性。",
                    "evidence_chunk_ids": [],
                    "confidence": 0.0,
                }

            # 生成整体总结
            overall_summary = self._generate_overall_summary(fields)

            # 判断阅读优先级
            read_priority = self._determine_priority(fields)

            # 去重 chunk_ids
            unique_chunk_ids = list(set(all_chunk_ids))

            return ToolResult(
                success=True,
                data={
                    **fields,
                    "overall_summary": overall_summary,
                    "read_priority": read_priority,
                    "source_chunk_ids": unique_chunk_ids,
                    "model_name": settings.get_llm_config()["model"],
                    "prompt_version": "v1.0",
                },
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _find_relevant_chunks(
        self,
        query: str,
        chunks: List[Dict[str, Any]],
        top_k: int = 3,
    ) -> List[Dict[str, Any]]:
        """
        从 chunks 中检索相关内容（简单关键词匹配）

        Args:
            query: 查询文本
            chunks: chunks 列表
            top_k: 返回数量

        Returns:
            List[Dict]: 相关 chunks
        """
        # 简单的关键词匹配
        query_words = set(query.lower().split())

        scored_chunks = []
        for chunk in chunks:
            text = chunk["text"].lower()
            score = sum(1 for word in query_words if word in text)
            scored_chunks.append((score, chunk))

        # 按分数排序
        scored_chunks.sort(key=lambda x: x[0], reverse=True)

        # 返回 top_k
        return [c[1] for c in scored_chunks[:top_k]]

    def _extract_field(
        self,
        field_name: str,
        query: str,
        chunk_texts: List[str],
    ) -> Dict[str, Any]:
        """
        提取单个字段

        Args:
            field_name: 字段名
            query: 查询文本
            chunk_texts: 相关 chunk 文本

        Returns:
            Dict: 字段结果
        """
        # 构建 prompt
        context = "\n\n".join(chunk_texts)
        prompt = f"""Based on the following paper excerpts, answer this question:
{query}

Paper excerpts:
{context}

Please provide a concise summary (2-4 sentences) based ONLY on the information in the excerpts.
If the information is not available in the excerpts, say "Information not available in the provided excerpts."
"""

        try:
            # 调用 LLM
            response = llm_client.chat(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=300,
                temperature=0.3,
            )

            # 估算置信度
            confidence = 0.8 if "not available" not in response.lower() else 0.3

            return {
                "summary": response.strip(),
                "confidence": confidence,
            }

        except Exception as e:
            return {
                "summary": f"提取失败: {str(e)}",
                "confidence": 0.0,
            }

    def _generate_overall_summary(self, fields: Dict[str, Any]) -> str:
        """
        生成整体总结

        Args:
            fields: 字段数据

        Returns:
            str: 整体总结
        """
        summaries = []
        for field_name in ["problem", "method", "contribution", "results"]:
            field_data = fields.get(field_name, {})
            summary = field_data.get("summary", "")
            if summary and "not available" not in summary.lower():
                summaries.append(summary)

        if summaries:
            return " ".join(summaries[:3])[:500]
        return "无法生成整体总结"

    def _determine_priority(self, fields: Dict[str, Any]) -> str:
        """
        判断阅读优先级

        Args:
            fields: 字段数据

        Returns:
            str: 优先级
        """
        # 计算平均置信度
        confidences = []
        for field_name in self.REQUIRED_FIELDS:
            field_data = fields.get(field_name, {})
            confidence = field_data.get("confidence", 0)
            confidences.append(confidence)

        avg_confidence = sum(confidences) / len(confidences) if confidences else 0

        if avg_confidence >= 0.7:
            return "high"
        elif avg_confidence >= 0.4:
            return "medium"
        else:
            return "low"


# 创建全局实例
paper_note_extractor_tool = PaperNoteExtractorTool()
