"""
TaskPlan Repository

任务计划数据库操作。
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.task_plan import TaskPlan
from ..models.task_item import TaskItem


class TaskPlanRepository:
    """任务计划仓库"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, task_plan: TaskPlan) -> TaskPlan:
        """创建任务计划"""
        self.db.add(task_plan)
        self.db.flush()
        return task_plan

    def get_by_id(self, plan_id: str) -> Optional[TaskPlan]:
        """根据 ID 获取任务计划"""
        return self.db.query(TaskPlan).filter(TaskPlan.id == plan_id).first()

    def get_by_workspace(
        self,
        workspace_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> List[TaskPlan]:
        """获取工作区的任务计划"""
        return (
            self.db.query(TaskPlan)
            .filter(TaskPlan.workspace_id == workspace_id)
            .order_by(TaskPlan.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

    def get_latest_by_workspace(self, workspace_id: str) -> Optional[TaskPlan]:
        """获取工作区最新的任务计划"""
        return (
            self.db.query(TaskPlan)
            .filter(TaskPlan.workspace_id == workspace_id)
            .order_by(TaskPlan.created_at.desc())
            .first()
        )

    def count_by_workspace(self, workspace_id: str) -> int:
        """统计工作区的任务计划数"""
        return self.db.query(TaskPlan).filter(
            TaskPlan.workspace_id == workspace_id
        ).count()

    def update_status(self, plan_id: str, status: str) -> Optional[TaskPlan]:
        """更新任务计划状态"""
        plan = self.get_by_id(plan_id)
        if not plan:
            return None
        plan.status = status
        self.db.flush()
        return plan


class TaskItemRepository:
    """任务项仓库"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, task_item: TaskItem) -> TaskItem:
        """创建任务项"""
        self.db.add(task_item)
        self.db.flush()
        return task_item

    def create_batch(self, task_items: List[TaskItem]) -> List[TaskItem]:
        """批量创建任务项"""
        self.db.add_all(task_items)
        self.db.flush()
        return task_items

    def get_by_id(self, item_id: str) -> Optional[TaskItem]:
        """根据 ID 获取任务项"""
        return self.db.query(TaskItem).filter(TaskItem.id == item_id).first()

    def get_by_plan(self, plan_id: str) -> List[TaskItem]:
        """获取任务计划的所有任务项"""
        return (
            self.db.query(TaskItem)
            .filter(TaskItem.task_plan_id == plan_id)
            .order_by(TaskItem.order_index.asc())
            .all()
        )

    def update_status(self, item_id: str, status: str) -> Optional[TaskItem]:
        """更新任务项状态"""
        item = self.get_by_id(item_id)
        if not item:
            return None
        item.status = status
        self.db.flush()
        return item

    def update(self, item_id: str, **kwargs) -> Optional[TaskItem]:
        """更新任务项"""
        item = self.get_by_id(item_id)
        if not item:
            return None
        for key, value in kwargs.items():
            if hasattr(item, key):
                setattr(item, key, value)
        self.db.flush()
        return item
