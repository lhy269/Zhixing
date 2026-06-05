"""
Paper QA Service

单篇文献问答服务，整合 RAG 检索 + LLM 生成回答。
"""

import uuid
import logging
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from ..repositories.paper_repo import PaperRepository
from ..repositories.paper_chunk_repo import PaperChunkRepository
from ..repositories.paper_note_repo import PaperNoteRepository
from ..repositories.conversation_turn_repo import ConversationTurnRepository
from ..tools.rag.rag_retriever import rag_retriever_tool
from ..models.conversation_turn import ConversationTurn
from ..core.llm import llm_client
from ..core.config import settings
from ..prompts.paper_qa_prompt import build_paper_qa_prompt

logger = logging.getLogger(__name__)


class PaperQAService:
    """单篇文献问答服务"""

    def __init__(self, db: Session):
        self.db = db
        self.paper_repo = PaperRepository(db)
        self.paper_chunk_repo = PaperChunkRepository(db)
        self.paper_note_repo = PaperNoteRepository(db)
        self.conversation_repo = ConversationTurnRepository(db)

    def ask(
        self,
        paper_id: str,
        question: str,
        workspace_id: str = "default",
        top_k: int = 5,
    ) -> Dict[str, Any]:
        """
        对论文提问

        Args:
            paper_id: 论文 ID
            question: 用户问题
            workspace_id: 工作区 ID
            top_k: 检索的 chunk 数量

        Returns:
            Dict: 问答结果
        """
        # 1. 检查论文是否存在
        paper = self.paper_repo.get_by_id(paper_id)
        if not paper:
            return {
                "success": False,
                "error": "论文不存在",
            }

        # 2. 检查论文是否已完成索引
        chunk_count = self.paper_chunk_repo.count_by_paper_id(paper_id)
        if chunk_count == 0:
            return {
                "success": False,
                "error": "论文尚未完成索引，请先索引论文",
            }

        # 3. 保存用户问题
        user_turn = ConversationTurn(
            id=str(uuid.uuid4()),
            workspace_id=workspace_id,
            paper_id=paper_id,
            role="user",
            content=question,
            stage="qa",
        )
        self.conversation_repo.create(user_turn)

        # 4. RAG 检索相关 chunks
        retrieve_result = rag_retriever_tool.run(
            paper_id=paper_id,
            query=question,
            top_k=top_k,
        )

        chunks = []
        if retrieve_result.success:
            chunks = retrieve_result.data.get("results", [])

        # 5. 检查 RAG 是否有结果
        if not chunks:
            answer = "抱歉，根据现有论文内容，无法找到与您问题相关的证据。请尝试换一种方式提问，或者确认论文已正确索引。"

            # 保存回答
            assistant_turn = ConversationTurn(
                id=str(uuid.uuid4()),
                workspace_id=workspace_id,
                paper_id=paper_id,
                role="assistant",
                content=answer,
                stage="qa",
                metadata_json={"retrieved_chunks": 0, "warning": "no_evidence"},
            )
            self.conversation_repo.create(assistant_turn)
            self.db.commit()

            return {
                "success": True,
                "paper_id": paper_id,
                "question": question,
                "answer": answer,
                "retrieved_chunks": 0,
                "sources": [],
                "warning": "no_evidence",
            }

        # 6. 获取 PaperNote（如果有的话）
        paper_note = self.paper_note_repo.get_latest_by_paper_id(paper_id)
        note_summary = ""
        if paper_note:
            note_summary = self._format_paper_note(paper_note)

        # 7. 构建 prompt 并调用 LLM
        answer = self._generate_answer(
            paper_title=paper.title,
            question=question,
            chunks=chunks,
            note_summary=note_summary,
        )

        # 8. 保存 Agent 回答
        assistant_turn = ConversationTurn(
            id=str(uuid.uuid4()),
            workspace_id=workspace_id,
            paper_id=paper_id,
            role="assistant",
            content=answer,
            stage="qa",
            metadata_json={
                "retrieved_chunks": len(chunks),
                "chunk_ids": [c.get("chunk_id") for c in chunks],
            },
        )
        self.conversation_repo.create(assistant_turn)

        # 7. 提交事务
        self.db.commit()

        return {
            "success": True,
            "paper_id": paper_id,
            "question": question,
            "answer": answer,
            "retrieved_chunks": len(chunks),
            "sources": [
                {
                    "chunk_id": c.get("chunk_id"),
                    "chunk_index": c.get("chunk_index"),
                    "page_start": c.get("page_start"),
                    "page_end": c.get("page_end"),
                    "section_title": c.get("section_title"),
                    "score": c.get("score"),
                    "text_excerpt": c.get("text", "")[:200] + "..." if len(c.get("text", "")) > 200 else c.get("text", ""),
                }
                for c in chunks
            ],
        }

    def _generate_answer(
        self,
        paper_title: str,
        question: str,
        chunks: List[Dict],
        note_summary: str,
    ) -> str:
        """
        生成回答

        Args:
            paper_title: 论文标题
            question: 用户问题
            chunks: 检索到的 chunks
            note_summary: PaperNote 摘要

        Returns:
            str: 回答文本
        """
        # 构建上下文
        context_parts = []

        # 添加检索到的 chunks
        if chunks:
            context_parts.append("以下是论文中相关的片段：")
            for i, chunk in enumerate(chunks, 1):
                page = chunk.get("page_start", "?")
                section = chunk.get("section_title", "")
                text = chunk.get("text", "")
                context_parts.append(f"[片段 {i}] (第 {page} 页, {section})\n{text}")

        context = "\n\n".join(context_parts)

        # 使用 prompts/ 目录中的 prompt 模板
        prompt = build_paper_qa_prompt(
            paper_title=paper_title,
            question=question,
            context=context,
            note_summary=note_summary,
        )

        try:
            response = llm_client.chat(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=1000,
                temperature=0.3,
            )
            return response
        except Exception as e:
            logger.error(f"LLM 调用失败: {e}")
            return f"抱歉，生成回答时出现错误：{str(e)}"

    def _format_paper_note(self, paper_note) -> str:
        """
        格式化 PaperNote

        Args:
            paper_note: PaperNote 对象

        Returns:
            str: 格式化后的摘要
        """
        parts = []

        if paper_note.problem_json:
            parts.append(f"研究问题：{paper_note.problem_json.get('summary', '')}")
        if paper_note.method_json:
            parts.append(f"研究方法：{paper_note.method_json.get('summary', '')}")
        if paper_note.contribution_json:
            parts.append(f"主要贡献：{paper_note.contribution_json.get('summary', '')}")
        if paper_note.results_json:
            parts.append(f"实验结果：{paper_note.results_json.get('summary', '')}")
        if paper_note.overall_summary:
            parts.append(f"总体摘要：{paper_note.overall_summary}")

        return "\n".join(parts) if parts else ""

    def get_paper_conversation(
        self,
        paper_id: str,
        page: int = 1,
        page_size: int = 50,
    ) -> List[Dict]:
        """
        获取论文的对话历史

        Args:
            paper_id: 论文 ID
            page: 页码
            page_size: 每页数量

        Returns:
            List[Dict]: 对话记录列表
        """
        turns = self.conversation_repo.get_by_paper(
            paper_id=paper_id,
            page=page,
            page_size=page_size,
        )

        return [
            {
                "id": turn.id,
                "role": turn.role,
                "content": turn.content,
                "created_at": turn.created_at.isoformat(),
            }
            for turn in turns
        ]
