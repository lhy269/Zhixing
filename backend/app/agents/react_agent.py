"""
ReAct Agent

实现 ReAct (Reasoning + Acting) 推理循环。
"""

from typing import Dict, Any, List, Optional
from pydantic import BaseModel
from ..core.llm import llm_client
from ..tools.registry import tool_registry


class ReActStep(BaseModel):
    """ReAct 步骤"""
    step_type: str  # observe, think, act
    content: str
    tool_name: Optional[str] = None
    tool_input: Optional[Dict] = None
    tool_output: Optional[Dict] = None


class ReActResult(BaseModel):
    """ReAct 执行结果"""
    success: bool
    response: str
    steps: List[ReActStep] = []
    tool_called: List[str] = []
    tool_results: List[Dict] = []
    reasoning_summary: str = ""


class ReActAgent:
    """ReAct Agent"""

    def __init__(self):
        self.tool_registry = tool_registry
        self.max_steps = 5

    def run(
        self,
        message: str,
        intent: str,
        context: Dict = None,
        agent_run_id: str = None,
    ) -> ReActResult:
        """
        执行 ReAct 循环

        Args:
            message: 用户输入
            intent: 意图
            context: 上下文信息
            agent_run_id: Agent 运行 ID（用于记录 ToolCall）

        Returns:
            ReActResult: 执行结果
        """
        steps = []
        tool_called = []
        tool_results = []

        # 根据意图选择工具
        tool_name = self._select_tool(intent, message)

        if tool_name:
            # 执行工具
            step = self._execute_tool(tool_name, message, context, agent_run_id=agent_run_id)
            steps.append(step)

            if step.tool_output:
                tool_called.append(tool_name)
                tool_results.append(step.tool_output)

            # 生成响应
            response = self._generate_response(message, intent, step.tool_output)
            reasoning_summary = self._generate_reasoning_summary(steps)
        else:
            # 普通聊天
            response = self._generate_chat_response(message)
            reasoning_summary = "用户输入为普通聊天，直接回复。"

        return ReActResult(
            success=True,
            response=response,
            steps=steps,
            tool_called=tool_called,
            tool_results=tool_results,
            reasoning_summary=reasoning_summary,
        )

    def _select_tool(self, intent: str, message: str) -> Optional[str]:
        """
        根据意图选择工具

        Args:
            intent: 意图
            message: 用户输入

        Returns:
            Optional[str]: 工具名称
        """
        tool_mapping = {
            "paper_search": "openalex_search",
            "arxiv_search": "arxiv_search",
            "pdf_upload": "paper_metadata_pipeline",
            "paper_index": "pdf_chunker",
            "paper_retrieve": "rag_retriever",
            "paper_qa": None,  # 待实现
            "task_planning": None,  # 待实现
            "code_planning": None,  # 待实现
            "report_generation": None,  # 待实现
        }

        tool_name = tool_mapping.get(intent)

        # 如果是 paper_search，检查是否指定了 arxiv
        if intent == "paper_search" and "arxiv" in message.lower():
            tool_name = "arxiv_search"

        return tool_name

    def _execute_tool(
        self,
        tool_name: str,
        message: str,
        context: Dict = None,
        agent_run_id: str = None,
    ) -> ReActStep:
        """
        执行工具

        Args:
            tool_name: 工具名称
            message: 用户输入
            context: 上下文
            agent_run_id: Agent 运行 ID（用于记录 ToolCall）

        Returns:
            ReActStep: 执行步骤
        """
        # 提取查询关键词
        query = self._extract_query(message)

        # 根据工具类型构建不同的输入
        if tool_name in ["openalex_search", "arxiv_search"]:
            tool_input = {"query": query, "max_results": 10}
        elif tool_name == "pdf_chunker":
            # 需要 paper_id 和 text
            tool_input = {"paper_id": "test", "text": query}
        elif tool_name == "rag_retriever":
            # 需要 paper_id 和 query
            tool_input = {"paper_id": "test", "query": query}
        elif tool_name == "paper_metadata_pipeline":
            # 需要 pdf_path
            tool_input = {"pdf_path": query}
        else:
            tool_input = {"query": query}

        # 执行工具（传递 agent_run_id 用于记录 ToolCall）
        tool_result = self.tool_registry.execute_tool(
            tool_name, agent_run_id=agent_run_id, **tool_input
        )

        return ReActStep(
            step_type="act",
            content=f"执行工具 {tool_name}",
            tool_name=tool_name,
            tool_input=tool_input,
            tool_output=tool_result.model_dump() if tool_result else None,
        )

    def _extract_query(self, message: str) -> str:
        """
        从用户输入中提取查询关键词

        Args:
            message: 用户输入

        Returns:
            str: 查询关键词
        """
        # 移除常见动词
        remove_words = ["搜索", "查找", "找论文", "找文献", "search", "find", "帮我", "请"]
        query = message
        for word in remove_words:
            query = query.replace(word, "")
        return query.strip()

    def _generate_response(self, message: str, intent: str, tool_output: Dict) -> str:
        """
        生成响应

        Args:
            message: 用户输入
            intent: 意图
            tool_output: 工具输出

        Returns:
            str: 响应文本
        """
        if not tool_output:
            return "抱歉，工具执行失败。"

        if intent in ["paper_search", "arxiv_search"]:
            papers = tool_output.get("data", {}).get("papers", [])
            if papers:
                response = f"找到 {len(papers)} 篇相关论文：\n\n"
                for i, paper in enumerate(papers[:5], 1):
                    title = paper.get("title", "未知标题")
                    authors = ", ".join(paper.get("authors", [])[:3])
                    response += f"{i}. {title}\n   作者：{authors}\n\n"
                return response
            else:
                return "未找到相关论文，请尝试其他关键词。"

        elif intent == "pdf_upload":
            return "PDF 上传并解析成功！"

        else:
            return "操作完成。"

    def _generate_chat_response(self, message: str) -> str:
        """
        生成聊天响应

        Args:
            message: 用户输入

        Returns:
            str: 响应文本
        """
        prompt = f"""你是一个知识研发助手，帮助用户进行文献调研、任务拆解、代码规划等工作。

用户输入：{message}

请用简洁友好的语言回复。"""

        try:
            return llm_client.chat(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=500,
                temperature=0.7,
            )
        except Exception as e:
            return "你好，有什么可以帮助你的？"

    def _generate_reasoning_summary(self, steps: List[ReActStep]) -> str:
        """
        生成推理摘要

        Args:
            steps: ReAct 步骤列表

        Returns:
            str: 推理摘要
        """
        if not steps:
            return "无需推理，直接回复。"

        summary = "推理过程：\n"
        for i, step in enumerate(steps, 1):
            summary += f"{i}. {step.content}\n"
            if step.tool_name:
                summary += f"   调用工具：{step.tool_name}\n"

        return summary


# 创建全局实例
react_agent = ReActAgent()
