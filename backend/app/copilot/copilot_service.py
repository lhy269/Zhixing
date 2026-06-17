"""
Copilot Service — 按 intent 编排调用已有 Service，返回统一 actions trace。
"""

import uuid
import time
import logging
from typing import Dict, Any, List, Optional

from .intent_planner import intent_planner

logger = logging.getLogger(__name__)

# 轻量内存 Session
_COPILOT_SESSIONS: Dict[str, Dict[str, Any]] = {}

MAX_SESSION_MESSAGES = 12


def _get_session(session_id: Optional[str]) -> Dict[str, Any]:
    if session_id and session_id in _COPILOT_SESSIONS:
        return _COPILOT_SESSIONS[session_id]
    sid = str(uuid.uuid4())
    _COPILOT_SESSIONS[sid] = {
        "session_id": sid,
        "messages": [],
        "style_preferences": [],
        "last_source_ids": [],
    }
    return _COPILOT_SESSIONS[sid]


class CopilotService:
    """统一 Copilot 服务。"""

    def chat(
        self,
        workspace_id: str,
        message: str,
        session_id: Optional[str] = None,
        source_ids: Optional[List[str]] = None,
        mode: str = "auto",
        top_k: int = 5,
        use_writing_style: bool = True,
        requirements: str = "",
    ) -> Dict[str, Any]:
        """
        处理一条用户消息，返回统一响应。
        """
        session = _get_session(session_id)
        sid = session["session_id"]

        # 更新 session
        session["messages"].append({"role": "user", "content": message[:2000]})
        if source_ids:
            session["last_source_ids"] = source_ids
        if len(session["messages"]) > MAX_SESSION_MESSAGES:
            session["messages"] = session["messages"][-MAX_SESSION_MESSAGES:]

        has_sources = bool(source_ids or session["last_source_ids"])
        plan = intent_planner.plan(message, mode=mode, has_sources=has_sources)

        intent = plan["intent"]
        actions: List[Dict] = []
        result = {
            "success": True,
            "session_id": sid,
            "intent": intent,
            "answer": "",
            "actions": actions,
            "evidence_pack": {},
            "citation_map": {},
            "report": {},
            "plan": plan,
        }

        # ── Dispatch ──
        if intent == "knowledge_qa":
            self._handle_qa(workspace_id, message, source_ids or session["last_source_ids"],
                          top_k, actions, result)

        elif intent == "report_generation":
            # source_ids 已在 session 中，不需要显式传递
            if source_ids:
                session["last_source_ids"] = source_ids
            self._handle_report(workspace_id, message, session, requirements,
                              use_writing_style, actions, result)

        elif intent == "style_update":
            self._handle_style(message, session, actions, result)

        elif intent == "project_alignment":
            self._handle_alignment(workspace_id, actions, result)

        elif intent == "chat":
            result["answer"] = (
                "您好！我是知行工作台的知识助手。您可以：\n"
                "• 上传文档后问我: 这篇论文的方法是什么\n"
                "• 基于已有材料: 生成一份正式周报\n"
                "• 设置: 以后用更正式的科研汇报风格\n\n"
                + (plan.get("hint", ""))
            )

        # 保存 assistant response
        session["messages"].append({"role": "assistant", "content": result["answer"][:2000]})

        return result

    # ── Handlers ──

    def _handle_qa(self, workspace_id, question, source_ids, top_k, actions, result):
        from ..db.session import SessionLocal
        from ..core.vector_store_factory import get_vector_store
        from ..services.knowledge_qa_service import KnowledgeQAService

        t0 = time.time()
        db = SessionLocal()
        try:
            vs = get_vector_store()
            qa = KnowledgeQAService(db, vs)
            qa_result = qa.ask(workspace_id=workspace_id, question=question,
                              source_ids=source_ids, top_k=top_k)
            latency = int((time.time() - t0) * 1000)
            actions.append({
                "type": "knowledge_qa", "tool": "KnowledgeQAService",
                "status": "completed", "latency_ms": latency,
            })
            result["answer"] = qa_result.get("answer", "")
            result["evidence_pack"] = qa_result.get("evidence_pack", {})
            result["citation_map"] = qa_result.get("citation_map", {})
        except Exception as e:
            actions.append({"type": "knowledge_qa", "status": "failed", "error": str(e)})
            result["answer"] = f"问答失败: {str(e)}"
        finally:
            db.close()

    def _handle_report(self, workspace_id, message, session, requirements,
                       use_writing_style, actions, result):
        from ..db.session import SessionLocal
        from ..core.vector_store_factory import get_vector_store
        from ..services.report_composer_service import ReportComposerService
        from ..services.writing_style_service import WritingStyleService

        t0 = time.time()
        db = SessionLocal()
        try:
            vs = get_vector_store()
            composer = ReportComposerService(db, vs)

            # 构建 work_notes：用户消息 + 最近消息摘要
            recent = session.get("messages", [])
            user_msgs = [m["content"] for m in recent[-6:] if m["role"] == "user"]
            work_notes = message + "\n" + "\n".join(user_msgs[:-1])

            # 构建 requirements：用户要求 + style preferences
            style_prefs = session.get("style_preferences", [])
            req = requirements or ""
            if style_prefs:
                req += "\n风格要求：" + "; ".join(style_prefs)

            # 加载写作风格
            style_profile = None
            if use_writing_style:
                try:
                    style_svc = WritingStyleService(db)
                    latest = style_svc.get_latest(workspace_id)
                    if latest:
                        style_profile = latest.get("profile")
                except Exception:
                    pass

            # 自动生成标题
            title = f"汇报 - {message[:30]}"

            rep_result = composer.compose(
                workspace_id=workspace_id,
                title=title,
                source_ids=session.get("last_source_ids"),
                work_notes=work_notes,
                requirements=req,
                writing_style=style_profile,
            )

            latency = int((time.time() - t0) * 1000)
            actions.append({
                "type": "report_generation", "tool": "ReportComposerService",
                "status": "completed", "latency_ms": latency,
            })

            result["answer"] = rep_result.get("content", "")[:2000]
            result["report"] = {
                "document_id": rep_result.get("document_id"),
                "content": rep_result.get("content", ""),
                "critic_result": rep_result.get("critic_result", {}),
            }
            result["evidence_pack"] = rep_result.get("evidence_pack", {})
        except Exception as e:
            actions.append({"type": "report_generation", "status": "failed", "error": str(e)})
            result["answer"] = f"汇报生成失败: {str(e)}"
        finally:
            db.close()

    def _handle_style(self, message, session, actions, result):
        session["style_preferences"].append(message)
        if len(session["style_preferences"]) > 5:
            session["style_preferences"] = session["style_preferences"][-5:]
        actions.append({
            "type": "style_update", "tool": "CopilotSession",
            "status": "completed",
        })
        prefs = "；".join(session["style_preferences"])
        result["answer"] = f"已将该风格要求应用到后续汇报生成。当前风格偏好：{prefs}"

    def _handle_alignment(self, workspace_id, actions, result):
        from ..db.session import SessionLocal
        from ..services.project_alignment_service import ProjectAlignmentService

        t0 = time.time()
        db = SessionLocal()
        try:
            svc = ProjectAlignmentService(db)
            align_result = svc.align(workspace_id)
            latency = int((time.time() - t0) * 1000)
            actions.append({
                "type": "project_alignment", "tool": "ProjectAlignmentService",
                "status": "completed" if align_result.get("success") else "failed",
                "latency_ms": latency,
            })
            if align_result.get("success"):
                refs = align_result.get("reference_points", [])
                risks = align_result.get("risks", [])
                result["answer"] = (
                    f"项目对齐完成。可借鉴点：{len(refs)} 个；"
                    f"风险：{len(risks)} 个。"
                )
            else:
                result["answer"] = f"项目对齐失败: {align_result.get('error', '')}"
        except Exception as e:
            actions.append({"type": "project_alignment", "status": "failed", "error": str(e)})
            result["answer"] = f"项目对齐失败: {str(e)}"
        finally:
            db.close()


# 全局实例
copilot_service = CopilotService()
