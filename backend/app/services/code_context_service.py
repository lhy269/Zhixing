"""
CodeContext Service

代码上下文分析服务。
"""

import uuid
import json
import logging
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from ..repositories.code_context_repo import CodeContextRepository
from ..models.code_context import CodeContext
from ..core.llm import llm_client
from ..core.config import settings
from ..prompts.code_context_prompt import build_code_context_prompt

logger = logging.getLogger(__name__)


class CodeContextService:
    """代码上下文分析服务"""

    def __init__(self, db: Session):
        self.db = db
        self.context_repo = CodeContextRepository(db)

    def analyze(
        self,
        workspace_id: str,
        title: str,
        directory_tree: str,
        key_files: List[Dict[str, str]] = None,
        description: str = "",
    ) -> Dict[str, Any]:
        """
        分析代码上下文

        Args:
            workspace_id: 工作区 ID
            title: 上下文标题
            directory_tree: 目录树
            key_files: 关键文件列表 [{"path": "...", "content": "..."}]
            description: 用户描述

        Returns:
            Dict: 分析结果
        """
        # 1. 格式化关键文件内容
        key_files_content = ""
        if key_files:
            parts = []
            for f in key_files:
                parts.append(f"### {f.get('path', '未知文件')}\n```\n{f.get('content', '')}\n```")
            key_files_content = "\n\n".join(parts)

        # 2. 构建 prompt 并调用 LLM
        prompt = build_code_context_prompt(
            title=title,
            directory_tree=directory_tree,
            key_files_content=key_files_content,
            description=description,
        )

        try:
            response = llm_client.chat(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2000,
                temperature=0.3,
            )

            # 3. 解析 JSON 响应
            analysis_result = self._parse_response(response)

            # 4. 保存 CodeContext
            context = CodeContext(
                id=str(uuid.uuid4()),
                workspace_id=workspace_id,
                title=title,
                directory_tree=directory_tree,
                key_files=key_files or [],
                description=description,
                analysis_result=analysis_result,
                model_name=settings.get_llm_config()["model"],
            )
            self.context_repo.create(context)
            self.db.commit()

            return {
                "success": True,
                "context_id": context.id,
                "workspace_id": workspace_id,
                "title": title,
                "analysis_result": analysis_result,
            }

        except Exception as e:
            logger.error(f"代码上下文分析失败: {e}")
            return {
                "success": False,
                "error": f"代码上下文分析失败: {str(e)}",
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
            "architecture": response,
            "modules": [],
            "dependencies": [],
            "key_patterns": [],
            "suggestions": [],
        }

    def get_contexts(
        self,
        workspace_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        """
        获取工作区的代码上下文列表

        Args:
            workspace_id: 工作区 ID
            page: 页码
            page_size: 每页数量

        Returns:
            Dict: 代码上下文列表
        """
        contexts = self.context_repo.get_by_workspace(
            workspace_id=workspace_id,
            page=page,
            page_size=page_size,
        )

        total = self.context_repo.count_by_workspace(workspace_id)

        return {
            "contexts": [
                {
                    "id": c.id,
                    "workspace_id": c.workspace_id,
                    "title": c.title,
                    "directory_tree": c.directory_tree,
                    "key_files": c.key_files,
                    "description": c.description,
                    "analysis_result": c.analysis_result,
                    "model_name": c.model_name,
                    "created_at": c.created_at.isoformat(),
                    "updated_at": c.updated_at.isoformat(),
                }
                for c in contexts
            ],
            "total": total,
        }

    def get_context_by_id(self, context_id: str) -> Dict[str, Any]:
        """
        获取代码上下文详情

        Args:
            context_id: 代码上下文 ID

        Returns:
            Dict: 代码上下文详情
        """
        context = self.context_repo.get_by_id(context_id)
        if not context:
            return {"success": False, "error": "代码上下文不存在"}

        return {
            "success": True,
            "id": context.id,
            "workspace_id": context.workspace_id,
            "title": context.title,
            "directory_tree": context.directory_tree,
            "key_files": context.key_files,
            "description": context.description,
            "analysis_result": context.analysis_result,
            "model_name": context.model_name,
            "created_at": context.created_at.isoformat(),
            "updated_at": context.updated_at.isoformat(),
        }
