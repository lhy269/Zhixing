"""
MCP Tool Adapter

将 Tool Registry 中的工具适配为 MCP Tool 格式。
"""

import logging
from typing import Dict, Any, List

from ..tools.registry import tool_registry

logger = logging.getLogger(__name__)

# 暴露给 MCP 的工具白名单
MCP_EXPOSED_TOOLS = [
    "openalex_search",
    "arxiv_search",
    "pdf_parser",
    "rag_retriever",
    "knowledge_retrieval",
    "hybrid_retriever",
    "document_to_markdown",
    "chunk_embedder",
    "chunk_quality_report",
]


class MCPToolAdapter:
    """将 Tool Registry 适配为 MCP 协议格式。"""

    def __init__(self, registry=None):
        self.registry = registry or tool_registry

    def list_tools(self) -> List[Dict[str, Any]]:
        """列出可暴露的 MCP tools。"""
        tools = []
        for name in MCP_EXPOSED_TOOLS:
            tool = self.registry.get_tool(name)
            if tool is None:
                continue
            tools.append(self._adapt_tool(tool))
        return tools

    def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """调用工具。"""
        if name not in MCP_EXPOSED_TOOLS:
            return {"error": f"Tool not exposed via MCP: {name}"}

        tool = self.registry.get_tool(name)
        if tool is None:
            return {"error": f"Tool not found: {name}"}

        try:
            result = tool.run(**arguments)
            if result.success:
                return {
                    "success": True,
                    "data": self._safe_data(result.data),
                }
            else:
                return {
                    "success": False,
                    "error": result.error or "Tool execution failed",
                }
        except Exception as e:
            logger.error(f"MCP tool call failed: {name}: {e}")
            return {"success": False, "error": str(e)}

    def _adapt_tool(self, tool) -> Dict[str, Any]:
        """将 Tool 适配为 MCP Tool 格式。"""
        params = tool.parameters
        properties = params.get("properties", {})
        required = params.get("required", [])

        input_schema = {
            "type": "object",
            "properties": {},
        }
        if required:
            input_schema["required"] = required

        for prop_name, prop_info in properties.items():
            input_schema["properties"][prop_name] = {
                "type": prop_info.get("type", "string"),
                "description": prop_info.get("description", ""),
            }

        return {
            "name": tool.name,
            "description": tool.description,
            "inputSchema": input_schema,
        }

    @staticmethod
    def _safe_data(data: Dict) -> Dict:
        """确保 data 可序列化。"""
        if data is None:
            return {}
        safe = {}
        for k, v in data.items():
            if isinstance(v, (str, int, float, bool, list, dict, type(None))):
                # 截断长文本
                if isinstance(v, str) and len(v) > 5000:
                    safe[k] = v[:5000] + "..."
                else:
                    safe[k] = v
            else:
                safe[k] = str(v)[:1000]
        return safe


# 全局实例
mcp_tool_adapter = MCPToolAdapter()
