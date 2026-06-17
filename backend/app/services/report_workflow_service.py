"""
Report Workflow Service

基于 RAG + Wiki 的报告生成工作流。
实现四节点：Planner -> Retriever -> Writer -> Critic
每个节点写入 AgentStep，支持完整追踪。
"""

import uuid
import re
import time
import logging
from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session

from ..models.agent_run import AgentRun
from ..models.agent_step import AgentStep
from ..models.retrieval_trace import RetrievalTrace
from ..repositories.agent_run_repo import AgentRunRepository
from ..repositories.agent_trace_repo import AgentStepRepository, RetrievalTraceRepository
from ..repositories.report_document_repo import ReportDocumentRepository
from .knowledge_retrieval_service import KnowledgeRetrievalService
from .wiki_retrieval_service import WikiRetrievalService
from .evidence_service import build_citation_map

logger = logging.getLogger(__name__)


def _get_llm_client():
    """延迟导入 llm_client，避免模块级别初始化。"""
    from ..core.llm import llm_client
    return llm_client

# Planner Prompt
PLANNER_PROMPT_TEMPLATE = """你是一个报告规划专家。请根据用户需求，规划报告的结构。

## 报告标题

{title}

## 报告要求

{requirements}

## 可用证据数量

{evidence_count} 条

请输出报告大纲，包含：
1. 报告的章节结构（标题列表）
2. 每个章节需要覆盖的要点
3. 每个章节的检索关键词

以 JSON 格式返回：
```json
{{
    "outline": [
        {{
            "section_title": "章节标题",
            "key_points": ["要点1", "要点2"],
            "search_queries": ["检索关键词1", "检索关键词2"]
        }}
    ]
}}
```
请直接返回 JSON，不要添加其他说明。"""

# Writer Prompt
WRITER_PROMPT_TEMPLATE = """你是一个专业的报告撰写助手。请基于以下信息生成报告。

## 报告标题

{title}

## 报告大纲

{outline}

## 参考证据

{evidence_text}

## Wiki 知识

{wiki_text}

## 生成要求

1. 每个事实性结论必须标注引用来源，格式为 [E1]、[E2] 等
2. 报告结构清晰，按照大纲章节组织
3. 如果证据不足，请注明"需要补充更多资料"
4. 保持专业、简洁的风格

请生成报告："""

# Critic Prompt
CRITIC_PROMPT_TEMPLATE = """你是一个报告审核专家。请检查以下报告的引用完整性。

## 报告内容

{content}

## 可用证据 IDs

{evidence_ids}

## 审核要求

请检查：
1. 报告中的每个 [E?] 引用是否都有对应的证据
2. 是否有章节缺少引用
3. 是否有未被引用的证据

以 JSON 格式返回：
```json
{{
    "valid_citations": ["E1", "E2"],
    "invalid_citations": ["E3"],
    "missing_citations": ["E4"],
    "sections_without_citation": ["章节标题"],
    "pass": true/false,
    "issues": ["问题1", "问题2"]
}}
```
请直接返回 JSON，不要添加其他说明。"""


class ReportWorkflowService:
    """基于 RAG + Wiki 的报告生成工作流，四节点架构。"""

    def __init__(self, db: Session, vector_store=None):
        """
        初始化报告工作流服务。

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
        self.wiki_service = WikiRetrievalService(db)
        self.document_repo = ReportDocumentRepository(db)
        self.run_repo = AgentRunRepository(db)
        self.step_repo = AgentStepRepository(db)
        self.trace_repo = RetrievalTraceRepository(db)

    def generate(
        self,
        workspace_id: str,
        title: str,
        requirements: str = "",
        source_ids: Optional[List[str]] = None,
        use_wiki: bool = True,
    ) -> Dict[str, Any]:
        """
        生成报告，四节点工作流。

        Args:
            workspace_id: 工作区 ID
            title: 报告标题
            requirements: 报告要求
            source_ids: 限定知识源 ID 列表（可选）
            use_wiki: 是否使用 Wiki 知识

        Returns:
            {
                "success": bool,
                "agent_run_id": str,
                "document_id": str,
                "title": str,
                "content": str,
                "citation_map": dict,
                "evidence_pack": dict,
                "wiki_items": list,
                "critic_result": dict,
                "error": str,
            }
        """
        logger.info(f"开始生成报告: workspace={workspace_id}, title='{title}'")

        # 创建 AgentRun
        run_id = str(uuid.uuid4())
        agent_run = AgentRun(
            id=run_id,
            workspace_id=workspace_id,
            stage="report",
            intent="report_generation",
            input_message=f"生成报告: {title}",
            status="running",
        )
        self.run_repo.create(agent_run)
        self.run_repo.started(run_id)
        self.db.commit()

        step_order = 0
        start_time = time.time()

        # ========== Node 1: Planner ==========
        step_order += 1
        planner_step_id = str(uuid.uuid4())
        planner_step = AgentStep(
            id=planner_step_id,
            agent_run_id=run_id,
            workspace_id=workspace_id,
            step_type="llm_call",
            step_order=step_order,
            node_name="planner",
            input_json={"title": title, "requirements": requirements},
            status="running",
        )
        self.step_repo.create(planner_step)
        self.db.commit()

        planner_start = time.time()
        try:
            outline = self._plan(title, requirements)
            planner_latency = int((time.time() - planner_start) * 1000)
            self.step_repo.update_status(
                planner_step_id,
                status="completed",
                output_json={"outline": outline},
                latency_ms=planner_latency,
            )
        except Exception as e:
            logger.error(f"Planner 失败: {e}")
            self.step_repo.update_status(planner_step_id, status="failed", error=str(e))
            self.run_repo.fail(run_id, f"Planner 失败: {str(e)}")
            self.db.commit()
            return {"success": False, "agent_run_id": run_id, "error": str(e)}
        self.db.commit()

        # ========== Node 2: Retriever ==========
        step_order += 1
        retriever_step_id = str(uuid.uuid4())
        retriever_step = AgentStep(
            id=retriever_step_id,
            agent_run_id=run_id,
            workspace_id=workspace_id,
            step_type="retrieval",
            step_order=step_order,
            node_name="retriever",
            input_json={"source_ids": source_ids},
            status="running",
        )
        self.step_repo.create(retriever_step)
        self.db.commit()

        retriever_start = time.time()
        try:
            # 根据 outline 生成检索查询
            search_queries = self._extract_search_queries(outline, title, requirements)

            # 检索证据
            evidence_pack = self._retrieve(workspace_id, search_queries, source_ids)

            # 获取 Wiki 知识
            wiki_items = []
            wiki_text = "暂无 Wiki 知识"
            if use_wiki:
                try:
                    wiki_result = self.wiki_service.search(
                        workspace_id=workspace_id,
                        query=title,
                    )
                    wiki_items = wiki_result.get("items", [])
                    wiki_text = self._format_wiki_items(wiki_items)
                except Exception as e:
                    logger.warning(f"Wiki 检索失败: {e}")

            retriever_latency = int((time.time() - retriever_start) * 1000)
            self.step_repo.update_status(
                retriever_step_id,
                status="completed",
                output_json={"evidence_count": len(evidence_pack.get("items", []))},
                latency_ms=retriever_latency,
            )

            # 写入 RetrievalTrace
            trace = RetrievalTrace(
                id=str(uuid.uuid4()),
                agent_run_id=run_id,
                agent_step_id=retriever_step_id,
                workspace_id=workspace_id,
                query="; ".join(search_queries[:3]),
                filters_json={"workspace_id": workspace_id, "source_ids": source_ids},
                top_k=20,
                collection_name="knowledge_chunks",
                results_count=len(evidence_pack.get("items", [])),
                evidence_pack_json=evidence_pack,
                latency_ms=retriever_latency,
            )
            self.trace_repo.create(trace)

        except Exception as e:
            logger.error(f"Retriever 失败: {e}")
            self.step_repo.update_status(retriever_step_id, status="failed", error=str(e))
            self.run_repo.fail(run_id, f"Retriever 失败: {str(e)}")
            self.db.commit()
            return {"success": False, "agent_run_id": run_id, "error": str(e)}
        self.db.commit()

        # ========== Node 3: Writer ==========
        step_order += 1
        writer_step_id = str(uuid.uuid4())
        writer_step = AgentStep(
            id=writer_step_id,
            agent_run_id=run_id,
            workspace_id=workspace_id,
            step_type="llm_call",
            step_order=step_order,
            node_name="writer",
            input_json={"outline": outline},
            status="running",
        )
        self.step_repo.create(writer_step)
        self.db.commit()

        writer_start = time.time()
        try:
            content = self._write(title, requirements, outline, evidence_pack, wiki_text)
            writer_latency = int((time.time() - writer_start) * 1000)
            self.step_repo.update_status(
                writer_step_id,
                status="completed",
                output_json={"content_length": len(content)},
                latency_ms=writer_latency,
            )
        except Exception as e:
            logger.error(f"Writer 失败: {e}")
            self.step_repo.update_status(writer_step_id, status="failed", error=str(e))
            self.run_repo.fail(run_id, f"Writer 失败: {str(e)}")
            self.db.commit()
            return {"success": False, "agent_run_id": run_id, "error": str(e)}
        self.db.commit()

        # ========== Node 4: Critic ==========
        step_order += 1
        critic_step_id = str(uuid.uuid4())
        critic_step = AgentStep(
            id=critic_step_id,
            agent_run_id=run_id,
            workspace_id=workspace_id,
            step_type="validation",
            step_order=step_order,
            node_name="critic",
            input_json={"content_length": len(content)},
            status="running",
        )
        self.step_repo.create(critic_step)
        self.db.commit()

        critic_start = time.time()
        try:
            # 确定性检查：提取引用并验证
            citation_map = self._extract_citations(content, evidence_pack.get("items", []))
            valid_citation_map = build_citation_map(citation_map, evidence_pack)

            # Critic 检查
            critic_result = self._critic_deterministic(
                content, evidence_pack, valid_citation_map
            )

            critic_latency = int((time.time() - critic_start) * 1000)
            self.step_repo.update_status(
                critic_step_id,
                status="completed",
                output_json=critic_result,
                latency_ms=critic_latency,
            )

        except Exception as e:
            logger.error(f"Critic 失败: {e}")
            self.step_repo.update_status(critic_step_id, status="failed", error=str(e))
            critic_result = {"pass": False, "issues": [str(e)]}
            valid_citation_map = {}
        self.db.commit()

        # 保存报告文档
        document_id = str(uuid.uuid4())
        try:
            self.document_repo.create({
                "id": document_id,
                "workspace_id": workspace_id,
                "title": title,
                "content": content,
                "model_name": "knowledge_rag",
                "paper_count": {
                    "sections": self._extract_sections(content),
                    "citation_map": valid_citation_map,
                    "evidence_count": len(evidence_pack.get("items", [])),
                },
            })
        except Exception as e:
            logger.warning(f"报告保存失败: {e}")

        # 完成 AgentRun
        total_latency = int((time.time() - start_time) * 1000)
        self.run_repo.complete(
            run_id,
            output_response=f"报告生成完成: {title}",
            tool_called=["planner", "retriever", "writer", "critic"],
            reasoning_summary=f"证据 {len(evidence_pack.get('items', []))} 条, Wiki {len(wiki_items)} 条, 引用 {len(valid_citation_map)} 条",
        )
        self.db.commit()

        logger.info(f"报告生成完成: document_id={document_id}")

        return {
            "success": True,
            "agent_run_id": run_id,
            "document_id": document_id,
            "title": title,
            "content": content,
            "citation_map": valid_citation_map,
            "evidence_pack": evidence_pack,
            "wiki_items": wiki_items,
            "critic_result": critic_result,
        }

    def _plan(self, title: str, requirements: str) -> Dict[str, Any]:
        """Planner 节点：规划报告结构。"""
        prompt = PLANNER_PROMPT_TEMPLATE.format(
            title=title,
            requirements=requirements or "请生成一份结构清晰的报告",
            evidence_count="待检索",
        )

        response = _get_llm_client().chat(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=2000,
            temperature=0.3,
        )

        # 解析 JSON
        json_match = re.search(r'\{[\s\S]*\}', response)
        if json_match:
            import json
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

        # 默认大纲
        return {
            "outline": [
                {"section_title": "引言", "key_points": ["背景", "目标"], "search_queries": [title]},
                {"section_title": "主要内容", "key_points": ["分析", "结论"], "search_queries": [requirements]},
                {"section_title": "总结", "key_points": ["总结", "展望"], "search_queries": [title]},
            ]
        }

    def _extract_search_queries(
        self, outline: Dict, title: str, requirements: str
    ) -> List[str]:
        """从大纲中提取检索关键词。"""
        queries = [title]
        if requirements:
            queries.append(requirements)

        for section in outline.get("outline", []):
            queries.extend(section.get("search_queries", []))

        # 去重
        return list(dict.fromkeys(queries))[:10]

    def _retrieve(
        self, workspace_id: str, queries: List[str], source_ids: Optional[List[str]]
    ) -> Dict[str, Any]:
        """Retriever 节点：检索证据。"""
        all_items = []
        seen_ids = set()

        for query in queries:
            try:
                pack = self.retrieval_service.retrieve(
                    query=query,
                    workspace_id=workspace_id,
                    source_ids=source_ids,
                    top_k=10,
                )
                for item in pack.get("items", []):
                    item_id = item.get("chunk_id", "")
                    if item_id not in seen_ids:
                        seen_ids.add(item_id)
                        all_items.append(item)
            except Exception as e:
                logger.warning(f"检索失败: {query} - {e}")

        return {"items": all_items[:20]}

    def _write(
        self,
        title: str,
        requirements: str,
        outline: Dict,
        evidence_pack: Dict,
        wiki_text: str,
    ) -> str:
        """Writer 节点：生成报告内容。"""
        evidence_text = self._format_evidence(evidence_pack.get("items", []))
        outline_text = "\n".join(
            f"- {s.get('section_title', '')}" for s in outline.get("outline", [])
        )

        prompt = WRITER_PROMPT_TEMPLATE.format(
            title=title,
            outline=outline_text,
            evidence_text=evidence_text,
            wiki_text=wiki_text,
        )

        return _get_llm_client().chat(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=5000,
            temperature=0.3,
        )

    def _critic_deterministic(
        self,
        content: str,
        evidence_pack: Dict,
        citation_map: Dict,
    ) -> Dict[str, Any]:
        """Critic 节点：确定性检查。"""
        issues = []

        # 1. 提取报告中的所有引用
        cited_ids = set(re.findall(r'\[(E\d+)\]', content))
        valid_ids = set()
        for item in evidence_pack.get("items", []):
            valid_ids.add(item.get("evidence_id", ""))

        # 2. 检查无效引用
        invalid_citations = cited_ids - valid_ids
        if invalid_citations:
            issues.append(f"无效引用: {invalid_citations}")

        # 3. 检查未使用的证据
        unused_evidence = valid_ids - cited_ids
        if unused_evidence:
            issues.append(f"未使用的证据: {unused_evidence}")

        # 4. 检查是否有章节缺少引用
        sections = self._extract_sections(content)
        sections_without_citation = []
        for section in sections:
            section_citations = re.findall(r'\[(E\d+)\]', section.get("content", ""))
            if not section_citations and section.get("title") not in ["引言", "总结", "结论"]:
                sections_without_citation.append(section.get("title"))

        if sections_without_citation:
            issues.append(f"缺少引用的章节: {sections_without_citation}")

        return {
            "valid_citations": list(cited_ids & valid_ids),
            "invalid_citations": list(invalid_citations),
            "unused_evidence": list(unused_evidence),
            "sections_without_citation": sections_without_citation,
            "pass": len(invalid_citations) == 0 and len(sections_without_citation) == 0,
            "issues": issues,
        }

    def _format_evidence(self, items: List[Dict[str, Any]]) -> str:
        """格式化证据为文本。"""
        parts = []
        for i, item in enumerate(items):
            evidence_id = item.get("evidence_id", f"E{i+1}")
            source_title = item.get("source_title", "未知来源")
            section_title = item.get("section_title", "")
            text = item.get("text", "")

            desc = f"[{evidence_id}] 来源：{source_title}"
            if section_title:
                desc += f"，章节：{section_title}"
            desc += f"\n{text}"

            parts.append(desc)

        return "\n\n".join(parts)

    def _format_wiki_items(self, items: List[Dict[str, Any]]) -> str:
        """格式化 Wiki 条目为文本。"""
        if not items:
            return "暂无 Wiki 知识"

        parts = []
        for item in items:
            item_type = item.get("item_type", "未知类型")
            title = item.get("title", "")
            content = item.get("content_json", {})
            content_text = content.get("content", str(content))

            parts.append(f"[{item_type}] {title}\n{content_text}")

        return "\n\n".join(parts)

    def _extract_citations(
        self, content: str, items: List[Dict[str, Any]]
    ) -> Dict[str, List[str]]:
        """从报告内容中提取引用。"""
        citation_pattern = r'\[(E\d+)\]'
        found_citations = set(re.findall(citation_pattern, content))

        citation_map = {}
        if found_citations:
            citation_map["report"] = list(found_citations)

        return citation_map

    def _extract_sections(self, content: str) -> List[Dict[str, str]]:
        """从报告内容中提取章节。"""
        sections = []
        current_section = {"title": "引言", "content": ""}

        for line in content.split('\n'):
            header_match = re.match(r'^(#{1,3})\s+(.+)$', line)
            if header_match:
                if current_section["content"].strip():
                    sections.append(current_section)
                current_section = {
                    "title": header_match.group(2).strip(),
                    "content": "",
                }
            else:
                current_section["content"] += line + '\n'

        if current_section["content"].strip():
            sections.append(current_section)

        return sections
