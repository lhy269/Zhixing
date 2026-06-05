"""
ReportTemplate Service

汇报模板服务。
"""

import uuid
import os
import logging
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from ..repositories.report_template_repo import ReportTemplateRepository
from ..models.report_template import ReportTemplate
from ..core.config import settings

logger = logging.getLogger(__name__)


class ReportTemplateService:
    """汇报模板服务"""

    def __init__(self, db: Session):
        self.db = db
        self.template_repo = ReportTemplateRepository(db)

    def upload_and_parse(
        self,
        workspace_id: str,
        name: str,
        file_path: str,
    ) -> Dict[str, Any]:
        """
        上传并解析 Word 模板

        Args:
            workspace_id: 工作区 ID
            name: 模板名称
            file_path: 文件路径

        Returns:
            Dict: 解析结果
        """
        try:
            # 1. 检查文件是否存在
            if not os.path.exists(file_path):
                return {
                    "success": False,
                    "error": "文件不存在",
                }

            # 2. 解析 docx 标题结构
            headings = self._parse_docx_headings(file_path)

            # 3. 保存模板信息
            template = ReportTemplate(
                id=str(uuid.uuid4()),
                workspace_id=workspace_id,
                name=name,
                file_path=file_path,
                headings=headings,
            )
            self.template_repo.create(template)
            self.db.commit()

            return {
                "success": True,
                "template_id": template.id,
                "workspace_id": workspace_id,
                "name": name,
                "file_path": file_path,
                "headings": headings,
            }

        except Exception as e:
            logger.error(f"模板解析失败: {e}")
            return {
                "success": False,
                "error": f"模板解析失败: {str(e)}",
            }

    def _parse_docx_headings(self, file_path: str) -> List[Dict[str, Any]]:
        """
        解析 docx 标题结构

        Args:
            file_path: docx 文件路径

        Returns:
            List[Dict]: 标题结构
        """
        try:
            from docx import Document

            doc = Document(file_path)
            headings = []
            current_h1 = None

            for paragraph in doc.paragraphs:
                if paragraph.style.name.startswith('Heading 1'):
                    # 一级标题
                    current_h1 = {
                        "level": 1,
                        "text": paragraph.text,
                        "children": [],
                    }
                    headings.append(current_h1)
                elif paragraph.style.name.startswith('Heading 2'):
                    # 二级标题
                    h2 = {
                        "level": 2,
                        "text": paragraph.text,
                        "children": [],
                    }
                    if current_h1:
                        current_h1["children"].append(h2)
                    else:
                        headings.append(h2)

            return headings

        except ImportError:
            logger.warning("python-docx 未安装，无法解析 docx 文件")
            return []
        except Exception as e:
            logger.error(f"解析 docx 失败: {e}")
            return []

    def get_templates(
        self,
        workspace_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        """
        获取工作区的模板列表

        Args:
            workspace_id: 工作区 ID
            page: 页码
            page_size: 每页数量

        Returns:
            Dict: 模板列表
        """
        templates = self.template_repo.get_by_workspace(
            workspace_id=workspace_id,
            page=page,
            page_size=page_size,
        )

        total = self.template_repo.count_by_workspace(workspace_id)

        return {
            "templates": [
                {
                    "id": t.id,
                    "workspace_id": t.workspace_id,
                    "name": t.name,
                    "file_path": t.file_path,
                    "headings": t.headings,
                    "created_at": t.created_at.isoformat(),
                }
                for t in templates
            ],
            "total": total,
        }

    def get_template_by_id(self, template_id: str) -> Dict[str, Any]:
        """
        获取模板详情

        Args:
            template_id: 模板 ID

        Returns:
            Dict: 模板详情
        """
        template = self.template_repo.get_by_id(template_id)
        if not template:
            return {"success": False, "error": "模板不存在"}

        return {
            "success": True,
            "id": template.id,
            "workspace_id": template.workspace_id,
            "name": template.name,
            "file_path": template.file_path,
            "headings": template.headings,
            "created_at": template.created_at.isoformat(),
        }
