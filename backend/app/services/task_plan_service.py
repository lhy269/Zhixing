"""
TaskPlan Service

任务拆解服务。
"""

import uuid
import json
import logging
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from ..repositories.workspace_repo import WorkspaceRepository
from ..repositories.project_alignment_repo import ProjectAlignmentRepository
from ..repositories.task_plan_repo import TaskPlanRepository, TaskItemRepository
from ..models.task_plan import TaskPlan
from ..models.task_item import TaskItem
from ..core.llm import llm_client
from ..core.config import settings
from ..prompts.task_plan_prompt import build_task_plan_prompt

logger = logging.getLogger(__name__)


class TaskPlanService:
    """任务拆解服务"""

    def __init__(self, db: Session):
        self.db = db
        self.workspace_repo = WorkspaceRepository(db)
        self.alignment_repo = ProjectAlignmentRepository(db)
        self.plan_repo = TaskPlanRepository(db)
        self.item_repo = TaskItemRepository(db)

    def plan(
        self,
        workspace_id: str,
    ) -> Dict[str, Any]:
        """
        执行任务拆解

        Args:
            workspace_id: 工作区 ID

        Returns:
            Dict: 任务拆解结果
        """
        # 1. 获取 Workspace 状态
        workspace = self.workspace_repo.get_by_id(workspace_id)
        if not workspace:
            return {
                "success": False,
                "error": "工作区不存在",
            }

        # 2. 获取最新的 ProjectAlignment（如果有的话）
        alignment = self.alignment_repo.get_latest_by_workspace(workspace_id)
        alignment_summary = ""
        if alignment:
            alignment_summary = self._format_alignment(alignment)

        # 3. 构建 prompt 并调用 LLM
        prompt = build_task_plan_prompt(
            workspace_goal=workspace.goal or "暂未设置",
            current_progress=str(workspace.current_progress) if workspace.current_progress else "暂未记录",
            constraints=str(workspace.constraints) if workspace.constraints else "暂未设置",
            next_plan=str(workspace.next_plan) if workspace.next_plan else "暂未设置",
            alignment_summary=alignment_summary,
        )

        try:
            response = llm_client.chat(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2000,
                temperature=0.3,
            )

            # 4. 解析 JSON 响应
            plan_data = self._parse_response(response)

            # 5. 保存 TaskPlan
            task_plan = TaskPlan(
                id=str(uuid.uuid4()),
                workspace_id=workspace_id,
                title=plan_data.get("title", "任务计划"),
                description=plan_data.get("description", ""),
                model_name=settings.get_llm_config()["model"],
            )
            self.plan_repo.create(task_plan)

            # 6. 保存 TaskItem
            items_data = plan_data.get("items", [])
            task_items = []
            for i, item_data in enumerate(items_data):
                task_item = TaskItem(
                    id=str(uuid.uuid4()),
                    task_plan_id=task_plan.id,
                    title=item_data.get("title", f"任务 {i+1}"),
                    description=item_data.get("description", ""),
                    input_info=item_data.get("input_info", ""),
                    output_info=item_data.get("output_info", ""),
                    risks=item_data.get("risks", ""),
                    acceptance_criteria=item_data.get("acceptance_criteria", ""),
                    priority=item_data.get("priority", "medium"),
                    order_index=i,
                )
                task_items.append(task_item)

            self.item_repo.create_batch(task_items)
            self.db.commit()

            return {
                "success": True,
                "plan_id": task_plan.id,
                "workspace_id": workspace_id,
                "title": task_plan.title,
                "description": task_plan.description,
                "items": [
                    {
                        "id": item.id,
                        "title": item.title,
                        "description": item.description,
                        "input_info": item.input_info,
                        "output_info": item.output_info,
                        "risks": item.risks,
                        "acceptance_criteria": item.acceptance_criteria,
                        "priority": item.priority,
                        "status": item.status,
                        "order_index": item.order_index,
                    }
                    for item in task_items
                ],
            }

        except Exception as e:
            logger.error(f"任务拆解失败: {e}")
            return {
                "success": False,
                "error": f"任务拆解失败: {str(e)}",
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
            "title": "任务计划",
            "description": response,
            "items": [],
        }

    def _format_alignment(self, alignment) -> str:
        """
        格式化 ProjectAlignment

        Args:
            alignment: ProjectAlignment 对象

        Returns:
            str: 格式化后的摘要
        """
        parts = []

        if alignment.reference_points:
            parts.append("可借鉴点：")
            for item in alignment.reference_points[:3]:
                parts.append(f"- {item.get('title', '')}: {item.get('description', '')}")

        if alignment.risks:
            parts.append("\n风险：")
            for item in alignment.risks[:3]:
                parts.append(f"- {item.get('title', '')}: {item.get('description', '')}")

        if alignment.priorities:
            parts.append("\n优先级：")
            for item in alignment.priorities[:3]:
                parts.append(f"- {item.get('title', '')}: {item.get('description', '')}")

        return "\n".join(parts) if parts else ""

    def get_plans(
        self,
        workspace_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        """
        获取工作区的任务计划列表

        Args:
            workspace_id: 工作区 ID
            page: 页码
            page_size: 每页数量

        Returns:
            Dict: 任务计划列表
        """
        plans = self.plan_repo.get_by_workspace(
            workspace_id=workspace_id,
            page=page,
            page_size=page_size,
        )

        total = self.plan_repo.count_by_workspace(workspace_id)

        result_plans = []
        for plan in plans:
            items = self.item_repo.get_by_plan(plan.id)
            result_plans.append({
                "id": plan.id,
                "workspace_id": plan.workspace_id,
                "title": plan.title,
                "description": plan.description,
                "status": plan.status,
                "model_name": plan.model_name,
                "created_at": plan.created_at.isoformat(),
                "updated_at": plan.updated_at.isoformat(),
                "items": [
                    {
                        "id": item.id,
                        "task_plan_id": item.task_plan_id,
                        "title": item.title,
                        "description": item.description,
                        "input_info": item.input_info,
                        "output_info": item.output_info,
                        "risks": item.risks,
                        "acceptance_criteria": item.acceptance_criteria,
                        "priority": item.priority,
                        "status": item.status,
                        "order_index": item.order_index,
                        "created_at": item.created_at.isoformat(),
                    }
                    for item in items
                ],
            })

        return {
            "plans": result_plans,
            "total": total,
        }

    def get_plan_by_id(self, plan_id: str) -> Dict[str, Any]:
        """
        获取任务计划详情

        Args:
            plan_id: 任务计划 ID

        Returns:
            Dict: 任务计划详情
        """
        plan = self.plan_repo.get_by_id(plan_id)
        if not plan:
            return {"success": False, "error": "任务计划不存在"}

        items = self.item_repo.get_by_plan(plan.id)

        return {
            "success": True,
            "id": plan.id,
            "workspace_id": plan.workspace_id,
            "title": plan.title,
            "description": plan.description,
            "status": plan.status,
            "model_name": plan.model_name,
            "created_at": plan.created_at.isoformat(),
            "updated_at": plan.updated_at.isoformat(),
            "items": [
                {
                    "id": item.id,
                    "task_plan_id": item.task_plan_id,
                    "title": item.title,
                    "description": item.description,
                    "input_info": item.input_info,
                    "output_info": item.output_info,
                    "risks": item.risks,
                    "acceptance_criteria": item.acceptance_criteria,
                    "priority": item.priority,
                    "status": item.status,
                    "order_index": item.order_index,
                    "created_at": item.created_at.isoformat(),
                }
                for item in items
            ],
        }

    def update_task_status(
        self,
        plan_id: str,
        item_id: str,
        status: str,
    ) -> Dict[str, Any]:
        """
        更新任务状态

        Args:
            plan_id: 任务计划 ID
            item_id: 任务项 ID
            status: 新状态

        Returns:
            Dict: 更新结果
        """
        # 检查任务计划是否存在
        plan = self.plan_repo.get_by_id(plan_id)
        if not plan:
            return {"success": False, "error": "任务计划不存在"}

        # 检查任务项是否存在
        item = self.item_repo.get_by_id(item_id)
        if not item or item.task_plan_id != plan_id:
            return {"success": False, "error": "任务项不存在"}

        # 更新状态
        self.item_repo.update_status(item_id, status)

        # 检查是否所有任务都完成
        all_items = self.item_repo.get_by_plan(plan_id)
        all_completed = all(i.status == "completed" for i in all_items)
        if all_completed:
            self.plan_repo.update_status(plan_id, "completed")
        elif any(i.status == "in_progress" for i in all_items):
            self.plan_repo.update_status(plan_id, "in_progress")

        self.db.commit()

        return {
            "success": True,
            "plan_id": plan_id,
            "item_id": item_id,
            "status": status,
        }
