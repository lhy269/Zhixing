"""
CodePlan Service

代码规划服务。
"""

import uuid
import json
import logging
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from ..repositories.task_plan_repo import TaskPlanRepository, TaskItemRepository
from ..repositories.code_context_repo import CodeContextRepository
from ..repositories.code_plan_repo import CodePlanRepository
from ..models.code_plan import CodePlan
from ..core.llm import llm_client
from ..core.config import settings
from ..prompts.code_plan_prompt import (
    build_code_plan_prompt,
    format_task_plan_summary,
    format_code_context_summary,
)

logger = logging.getLogger(__name__)


class CodePlanService:
    """代码规划服务"""

    def __init__(self, db: Session):
        self.db = db
        self.task_plan_repo = TaskPlanRepository(db)
        self.task_item_repo = TaskItemRepository(db)
        self.code_context_repo = CodeContextRepository(db)
        self.code_plan_repo = CodePlanRepository(db)

    def plan(
        self,
        workspace_id: str,
        task_plan_id: str = None,
        code_context_id: str = None,
        requirements: str = "",
    ) -> Dict[str, Any]:
        """
        生成代码规划

        Args:
            workspace_id: 工作区 ID
            task_plan_id: 任务计划 ID（可选，默认使用最新的）
            code_context_id: 代码上下文 ID（可选，默认使用最新的）
            requirements: 额外需求

        Returns:
            Dict: 代码规划结果
        """
        # 1. 获取 TaskPlan
        if task_plan_id:
            task_plan = self.task_plan_repo.get_by_id(task_plan_id)
        else:
            task_plan = self.task_plan_repo.get_latest_by_workspace(workspace_id)

        task_plan_summary = "暂无任务计划"
        if task_plan:
            task_items = self.task_item_repo.get_by_plan(task_plan.id)
            task_plan_summary = format_task_plan_summary(task_plan, task_items)

        # 2. 获取 CodeContext
        if code_context_id:
            code_context = self.code_context_repo.get_by_id(code_context_id)
        else:
            code_context = self.code_context_repo.get_latest_by_workspace(workspace_id)

        code_context_summary = "暂无代码上下文"
        if code_context:
            code_context_summary = format_code_context_summary(code_context)

        # 3. 构建 prompt 并调用 LLM
        prompt = build_code_plan_prompt(
            task_plan_summary=task_plan_summary,
            code_context_summary=code_context_summary,
            requirements=requirements,
        )

        try:
            response = llm_client.chat(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=3000,
                temperature=0.3,
            )

            # 4. 解析 JSON 响应
            plan_data = self._parse_response(response)

            # 5. 保存 CodePlan
            code_plan = CodePlan(
                id=str(uuid.uuid4()),
                workspace_id=workspace_id,
                task_plan_id=task_plan.id if task_plan else None,
                code_context_id=code_context.id if code_context else None,
                title=plan_data.get("title", "代码规划"),
                description=plan_data.get("description", ""),
                file_suggestions=plan_data.get("file_suggestions", []),
                implementation_steps=plan_data.get("implementation_steps", []),
                claude_code_prompt=plan_data.get("claude_code_prompt", ""),
                cursor_prompt=plan_data.get("cursor_prompt", ""),
                model_name=settings.get_llm_config()["model"],
            )
            self.code_plan_repo.create(code_plan)
            self.db.commit()

            return {
                "success": True,
                "plan_id": code_plan.id,
                "workspace_id": workspace_id,
                "task_plan_id": task_plan.id if task_plan else None,
                "code_context_id": code_context.id if code_context else None,
                "title": code_plan.title,
                "description": code_plan.description,
                "file_suggestions": code_plan.file_suggestions,
                "implementation_steps": code_plan.implementation_steps,
                "claude_code_prompt": code_plan.claude_code_prompt,
                "cursor_prompt": code_plan.cursor_prompt,
            }

        except Exception as e:
            logger.error(f"代码规划失败: {e}")
            return {
                "success": False,
                "error": f"代码规划失败: {str(e)}",
            }

    def _parse_response(self, response: str) -> Dict[str, Any]:
        """
        解析 LLM 响应

        Args:
            response: LLM 响应文本

        Returns:
            Dict: 解析后的数据
        """
        try:
            # 尝试提取 JSON
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                json_str = response[json_start:json_end]
                return json.loads(json_str)
        except json.JSONDecodeError:
            pass

        # 如果解析失败，返回默认结构
        return {
            "title": "代码规划",
            "description": response,
            "file_suggestions": [],
            "implementation_steps": [],
            "claude_code_prompt": response,
            "cursor_prompt": response,
        }

    def get_plans(
        self,
        workspace_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        """
        获取工作区的代码规划列表

        Args:
            workspace_id: 工作区 ID
            page: 页码
            page_size: 每页数量

        Returns:
            Dict: 代码规划列表
        """
        plans = self.code_plan_repo.get_by_workspace(
            workspace_id=workspace_id,
            page=page,
            page_size=page_size,
        )

        total = self.code_plan_repo.count_by_workspace(workspace_id)

        return {
            "plans": [
                {
                    "id": p.id,
                    "workspace_id": p.workspace_id,
                    "task_plan_id": p.task_plan_id,
                    "code_context_id": p.code_context_id,
                    "title": p.title,
                    "description": p.description,
                    "file_suggestions": p.file_suggestions,
                    "implementation_steps": p.implementation_steps,
                    "claude_code_prompt": p.claude_code_prompt,
                    "cursor_prompt": p.cursor_prompt,
                    "model_name": p.model_name,
                    "created_at": p.created_at.isoformat(),
                }
                for p in plans
            ],
            "total": total,
        }

    def get_plan_by_id(self, plan_id: str) -> Dict[str, Any]:
        """
        获取代码规划详情

        Args:
            plan_id: 代码规划 ID

        Returns:
            Dict: 代码规划详情
        """
        plan = self.code_plan_repo.get_by_id(plan_id)
        if not plan:
            return {"success": False, "error": "代码规划不存在"}

        return {
            "success": True,
            "id": plan.id,
            "workspace_id": plan.workspace_id,
            "task_plan_id": plan.task_plan_id,
            "code_context_id": plan.code_context_id,
            "title": plan.title,
            "description": plan.description,
            "file_suggestions": plan.file_suggestions,
            "implementation_steps": plan.implementation_steps,
            "claude_code_prompt": plan.claude_code_prompt,
            "cursor_prompt": plan.cursor_prompt,
            "model_name": plan.model_name,
            "created_at": plan.created_at.isoformat(),
        }
