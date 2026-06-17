"""
Report Composer Service

统一的汇报生成服务，支持三种场景：
1. 只有材料：生成材料阅读/调研汇报
2. 只有用户工作描述：生成工作周报
3. 材料 + 用户工作描述：融合生成完整汇报
"""

import uuid
import time
import re
import logging
from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session

from ..models.agent_run import AgentRun
from ..models.agent_step import AgentStep
from ..repositories.agent_run_repo import AgentRunRepository
from ..repositories.agent_trace_repo import AgentStepRepository
from ..repositories.report_document_repo import ReportDocumentRepository
from .knowledge_retrieval_service import KnowledgeRetrievalService
from .evidence_service import build_citation_map

logger = logging.getLogger(__name__)


def _get_llm_client():
    """延迟导入 LLM client，避免测试收集和应用启动时初始化外部客户端。"""
    from ..core.llm import llm_client
    return llm_client

# 工作描述专业化 Prompt
WORK_NOTES_professional_PROMPT = """请将以下用户工作描述专业化、结构化，输出适合写入工作汇报的内容。

## 用户工作描述

{work_notes}

## 要求

1. 保持原始信息完整，不要遗漏任何工作内容
2. 使用专业、简洁的语言
3. 按工作模块或主题组织
4. 突出成果和进展
5. 不要添加虚构的内容

请直接输出专业化后的工作描述："""

# 材料汇报 Prompt
MATERIAL_REPORT_PROMPT = """请基于以下材料证据生成一份调研/阅读汇报。

## 汇报标题

{title}

## 汇报要求

{requirements}

## 材料证据

{evidence_text}

## 生成要求

1. 每个事实性结论必须标注引用来源，格式为 [E1]、[E2] 等
2. 报告结构清晰，包含标题、正文、结论
3. 如果证据不足，请注明"需要补充更多资料"
4. 保持专业、简洁的风格

请生成汇报："""

# 工作周报 Prompt
WORK_REPORT_PROMPT = """请基于以下工作描述生成一份工作周报。

## 汇报标题

{title}

## 工作描述

{work_summary}

## 汇报要求

{requirements}

## 生成要求

1. 按工作模块或主题组织
2. 突出成果和进展
3. 使用专业、简洁的语言
4. 不需要标注引用来源

请生成工作周报："""

# 融合汇报 Prompt
FUSION_REPORT_PROMPT = """请基于以下材料证据和工作描述，生成一份完整的汇报。

## 汇报标题

{title}

## 汇报要求

{requirements}

## 材料证据

{evidence_text}

## 工作描述

{work_summary}

## 生成要求

1. 材料相关事实必须标注引用来源，格式为 [E1]、[E2] 等
2. 工作描述部分不需要标注引用来源
3. 报告结构清晰，包含标题、正文、结论
4. 保持专业、简洁的风格

请生成汇报："""


class ReportComposerService:
    """统一的汇报生成服务。"""

    def __init__(self, db: Session, vector_store=None):
        """
        初始化汇报生成服务。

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
        self.run_repo = AgentRunRepository(db)
        self.step_repo = AgentStepRepository(db)
        self.document_repo = ReportDocumentRepository(db)

    def compose(
        self,
        workspace_id: str,
        title: str,
        report_type: str = "auto",
        source_ids: Optional[List[str]] = None,
        work_notes: Optional[str] = None,
        requirements: str = "",
        writing_style: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        生成汇报。

        Args:
            workspace_id: 工作区 ID
            title: 汇报标题
            report_type: 汇报类型（auto/material/work_notes/fusion）
            source_ids: 材料知识源 ID 列表
            work_notes: 用户工作描述
            requirements: 汇报要求

        Returns:
            {
                "success": bool,
                "agent_run_id": str,
                "document_id": str,
                "title": str,
                "content": str,
                "report_type": str,
                "citation_map": dict,
                "evidence_pack": dict,
                "work_summary": str,
                "critic_result": dict,
            }
        """
        logger.info(f"开始生成汇报: workspace={workspace_id}, title='{title}'")

        # 自动判断汇报类型
        has_material = source_ids and len(source_ids) > 0
        has_work_notes = work_notes and work_notes.strip()

        if report_type == "auto":
            if has_material and has_work_notes:
                report_type = "fusion"
            elif has_material:
                report_type = "material"
            elif has_work_notes:
                report_type = "work_notes"
            else:
                return {
                    "success": False,
                    "error": "必须提供 source_ids 或 work_notes 之一",
                }

        # 创建 AgentRun
        run_id = str(uuid.uuid4())
        agent_run = AgentRun(
            id=run_id,
            workspace_id=workspace_id,
            stage="report",
            intent="report_compose",
            input_message=f"生成汇报: {title}",
            status="running",
        )
        self.run_repo.create(agent_run)
        self.run_repo.started(run_id)
        self.db.commit()

        step_order = 0
        start_time = time.time()

        # ========== Step 1: 获取材料证据 ==========
        evidence_pack = {}
        citation_map = {}

        if has_material:
            step_order += 1
            step_id = str(uuid.uuid4())
            step = AgentStep(
                id=step_id,
                agent_run_id=run_id,
                workspace_id=workspace_id,
                step_type="retrieval",
                step_order=step_order,
                node_name="retrieve_evidence",
                input_json={"source_ids": source_ids},
                status="running",
            )
            self.step_repo.create(step)
            self.db.commit()

            step_start = time.time()
            try:
                evidence_pack = self.retrieval_service.retrieve(
                    query=title + " " + requirements,
                    workspace_id=workspace_id,
                    source_ids=source_ids,
                    top_k=20,
                )
                step_latency = int((time.time() - step_start) * 1000)
                self.step_repo.update_status(
                    step_id,
                    status="completed",
                    output_json={"evidence_count": len(evidence_pack.get("items", []))},
                    latency_ms=step_latency,
                )
            except Exception as e:
                logger.error(f"证据检索失败: {e}")
                self.step_repo.update_status(step_id, status="failed", error=str(e))
                self.run_repo.fail(run_id, f"证据检索失败: {str(e)}")
                self.db.commit()
                return {"success": False, "agent_run_id": run_id, "error": str(e)}
            self.db.commit()

        # ========== Step 2: 结构化工作描述 ==========
        work_summary = ""
        structured_notes = {}

        if has_work_notes:
            step_order += 1
            step_id = str(uuid.uuid4())
            step = AgentStep(
                id=step_id,
                agent_run_id=run_id,
                workspace_id=workspace_id,
                step_type="llm_call",
                step_order=step_order,
                node_name="structure_work_notes",
                input_json={"work_notes_length": len(work_notes)},
                status="running",
            )
            self.step_repo.create(step)
            self.db.commit()

            step_start = time.time()
            try:
                from .work_notes_structurer_service import WorkNotesStructurerService
                structurer = WorkNotesStructurerService()
                structured_notes = structurer.structure(work_notes)
                # 将结构化结果拼接为文本摘要供生成使用
                work_summary = self._format_structured_notes(structured_notes)
                step_latency = int((time.time() - step_start) * 1000)
                self.step_repo.update_status(
                    step_id,
                    status="completed",
                    output_json={"structured_items": sum(len(v) for v in structured_notes.values())},
                    latency_ms=step_latency,
                )
            except Exception as e:
                logger.error(f"工作描述结构化失败: {e}")
                self.step_repo.update_status(step_id, status="failed", error=str(e))
                work_summary = work_notes
            self.db.commit()

        # ========== Step 3: 生成汇报 ==========
        step_order += 1
        step_id = str(uuid.uuid4())
        step = AgentStep(
            id=step_id,
            agent_run_id=run_id,
            workspace_id=workspace_id,
            step_type="llm_call",
            step_order=step_order,
            node_name="generate_report",
            input_json={"report_type": report_type},
            status="running",
        )
        self.step_repo.create(step)
        self.db.commit()

        step_start = time.time()
        try:
            content = self._generate_report(
                report_type=report_type,
                title=title,
                requirements=requirements,
                evidence_pack=evidence_pack,
                work_summary=work_summary,
                writing_style=writing_style,
            )
            step_latency = int((time.time() - step_start) * 1000)
            self.step_repo.update_status(
                step_id,
                status="completed",
                output_json={"content_length": len(content)},
                latency_ms=step_latency,
            )
        except Exception as e:
            logger.error(f"汇报生成失败: {e}")
            self.step_repo.update_status(step_id, status="failed", error=str(e))
            self.run_repo.fail(run_id, f"汇报生成失败: {str(e)}")
            self.db.commit()
            return {"success": False, "agent_run_id": run_id, "error": str(e)}
        self.db.commit()

        # ========== Step 4: 验证 ==========
        step_order += 1
        step_id = str(uuid.uuid4())
        step = AgentStep(
            id=step_id,
            agent_run_id=run_id,
            workspace_id=workspace_id,
            step_type="validation",
            step_order=step_order,
            node_name="critic",
            input_json={"report_type": report_type},
            status="running",
        )
        self.step_repo.create(step)
        self.db.commit()

        step_start = time.time()

        # 提取引用
        if has_material:
            citation_map = self._extract_citations(content, evidence_pack.get("items", []))
            citation_map = build_citation_map(citation_map, evidence_pack)

        # Critic 检查（增强版）
        try:
            from .report_quality_critic_service import ReportQualityCriticService
            critic_svc = ReportQualityCriticService()
            critic_result = critic_svc.review(
                content=content,
                work_notes=work_notes or "",
                evidence_pack=evidence_pack,
                writing_style=writing_style,
            )
        except Exception as e:
            logger.warning(f"Enhanced critic failed, using basic check: {e}")
            critic_result = self._critic_check(
                content=content, report_type=report_type,
                evidence_pack=evidence_pack, citation_map=citation_map,
            )

        step_latency = int((time.time() - step_start) * 1000)
        self.step_repo.update_status(
            step_id,
            status="completed",
            output_json=critic_result,
            latency_ms=step_latency,
        )
        self.db.commit()

        # ========== 保存报告文档 ==========
        document_id = str(uuid.uuid4())
        try:
            self.document_repo.create({
                "id": document_id,
                "workspace_id": workspace_id,
                "title": title,
                "content": content,
                "model_name": "report_composer",
                "paper_count": len(evidence_pack.get("items", [])),
            })
            document_saved = True
        except Exception as e:
            logger.warning(f"报告保存失败: {e}")
            document_saved = False

        # ========== 完成 AgentRun ==========
        total_latency = int((time.time() - start_time) * 1000)
        self.run_repo.complete(
            run_id,
            output_response=f"汇报生成完成: {title}",
            tool_called=["report_composer"],
            reasoning_summary=f"类型: {report_type}, 证据: {len(evidence_pack.get('items', []))} 条",
        )
        self.db.commit()

        logger.info(f"汇报生成完成: document_id={document_id}")

        return {
            "success": True,
            "agent_run_id": run_id,
            "document_id": document_id,
            "title": title,
            "content": content,
            "report_type": report_type,
            "citation_map": citation_map,
            "evidence_pack": evidence_pack,
            "work_summary": work_summary,
            "critic_result": critic_result,
            "document_saved": document_saved,
            "structured_notes": structured_notes if has_work_notes else {},
        }

    def _generate_report(
        self,
        report_type: str,
        title: str,
        requirements: str,
        evidence_pack: Dict,
        work_summary: str,
        writing_style: Optional[Dict] = None,
    ) -> str:
        """根据类型生成汇报内容，注入写作风格。"""
        evidence_text = self._format_evidence(evidence_pack.get("items", []))
        style_section = self._format_style_for_prompt(writing_style) if writing_style else ""

        if report_type == "material":
            prompt = MATERIAL_REPORT_PROMPT.format(
                title=title,
                requirements=requirements or "请生成一份材料阅读汇报",
                evidence_text=evidence_text,
            )
        elif report_type == "work_notes":
            prompt = WORK_REPORT_PROMPT.format(
                title=title,
                work_summary=work_summary,
                requirements=requirements or "请生成一份工作周报",
            )
        elif report_type == "fusion":
            prompt = FUSION_REPORT_PROMPT.format(
                title=title,
                requirements=requirements or "请生成一份完整的汇报",
                evidence_text=evidence_text,
                work_summary=work_summary,
            )
        else:
            raise ValueError(f"不支持的汇报类型: {report_type}")

        if style_section:
            prompt += f"\n\n## 写作风格要求\n\n请尽量遵循以下风格：\n{style_section}"

        return _get_llm_client().chat(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=5000,
            temperature=0.3,
        )

    def _format_style_for_prompt(self, style: Dict) -> str:
        """将写作风格 profile 格式化为 prompt 片段。"""
        parts = []
        if style.get("tone"):
            parts.append(f"- 语气: {style['tone']}")
        if style.get("structure"):
            parts.append(f"- 结构: {style['structure']}")
        if style.get("sentence_style"):
            parts.append(f"- 句式: {style['sentence_style']}")
        phrases = style.get("phrases", [])
        if phrases:
            parts.append(f"- 常用表达: {', '.join(phrases[:5])}")
        rules = style.get("rules", [])
        if rules:
            parts.append(f"- 写作规则: {', '.join(rules[:5])}")
        avoid = style.get("avoid", [])
        if avoid:
            parts.append(f"- 避免: {', '.join(avoid[:5])}")
        return "\n".join(parts)

    def _format_structured_notes(self, notes: Dict) -> str:
        """将结构化工作描述格式化为文本摘要。"""
        parts = []
        if notes.get("reading"):
            parts.append("## 阅读材料\n" + "\n".join(f"- {r}" for r in notes["reading"]))
        if notes.get("implementation"):
            parts.append("## 实现工作\n" + "\n".join(f"- {r}" for r in notes["implementation"]))
        if notes.get("evaluation"):
            parts.append("## 评估测试\n" + "\n".join(f"- {r}" for r in notes["evaluation"]))
        if notes.get("findings"):
            parts.append("## 发现与结论\n" + "\n".join(f"- {r}" for r in notes["findings"]))
        if notes.get("next_plan"):
            parts.append("## 下一步计划\n" + "\n".join(f"- {r}" for r in notes["next_plan"]))
        if notes.get("risks"):
            parts.append("## 风险与问题\n" + "\n".join(f"- {r}" for r in notes["risks"]))
        return "\n\n".join(parts) if parts else "暂无结构化工作描述"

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

        return "\n\n".join(parts) if parts else "暂无材料证据"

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

    def _critic_check(
        self,
        content: str,
        report_type: str,
        evidence_pack: Dict,
        citation_map: Dict,
    ) -> Dict[str, Any]:
        """
        Critic 检查。

        规则：
        - 材料事实需要 citation
        - 用户工作描述不需要 citation
        - 没有材料时不能因为缺 citation 判失败
        """
        issues = []
        pass_check = True

        # 如果有材料，检查 citation
        if report_type in ("material", "fusion"):
            evidence_items = evidence_pack.get("items", [])
            if evidence_items:
                # 检查是否有 citation
                cited_ids = set()
                for section_citations in citation_map.values():
                    cited_ids.update(section_citations)

                if not cited_ids:
                    issues.append("有材料但没有 citation")
                    # 对于 fusion 模式，这不是致命错误
                    if report_type == "material":
                        pass_check = False

        # 检查内容长度
        if len(content) < 100:
            issues.append("汇报内容过短")
            pass_check = False

        return {
            "pass": pass_check,
            "report_type": report_type,
            "has_material": report_type in ("material", "fusion"),
            "has_work_notes": report_type in ("work_notes", "fusion"),
            "citation_count": sum(len(v) for v in citation_map.values()),
            "issues": issues,
        }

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


# 全局实例（需要在运行时注入 vector_store 和 db）
# report_composer_service = ReportComposerService(db, vector_store)
