"""
MCP Tool Adapter 测试
"""

import pytest
from app.mcp.tool_adapter import MCPToolAdapter, MCP_EXPOSED_TOOLS
from app.tools.registry import tool_registry


@pytest.fixture
def adapter():
    return MCPToolAdapter(tool_registry)


class TestMCPToolAdapter:
    def test_list_tools(self, adapter):
        tools = adapter.list_tools()
        assert len(tools) > 0
        names = [t["name"] for t in tools]
        assert "rag_retriever" in names
        assert "openalex_search" in names

    def test_tool_schema_format(self, adapter):
        tools = adapter.list_tools()
        for t in tools:
            assert "name" in t
            assert "description" in t
            assert "inputSchema" in t
            assert "properties" in t["inputSchema"]

    def test_call_known_tool(self, adapter):
        # openalex_search 需要 query 参数但不需要真实 API
        result = adapter.call_tool("openalex_search", {"query": "test", "max_results": 1})
        assert isinstance(result, dict)

    def test_call_unexposed_tool(self, adapter):
        result = adapter.call_tool("secret_tool", {})
        assert "error" in result

    def test_call_nonexistent_tool(self, adapter):
        result = adapter.call_tool("rag_retriever", {"paper_id": "x", "query": "test"})
        # rag_retriever 在 ChromaDB 模式下可能失败，但不应该崩溃
        assert isinstance(result, dict)

    def test_only_exposed_tools(self, adapter):
        tools = adapter.list_tools()
        exposed_names = {t["name"] for t in tools}
        for name in exposed_names:
            assert name in MCP_EXPOSED_TOOLS, f"{name} not in whitelist"

    def test_safe_data_truncation(self):
        long_data = {"text": "x" * 6000}
        safe = MCPToolAdapter._safe_data(long_data)
        assert len(safe["text"]) <= 5100  # truncated text


class TestMCPServer:
    def test_initialize_response(self):
        from app.mcp.server import _handle_request
        resp = _handle_request("initialize", {}, 1)
        assert resp["result"]["serverInfo"]["name"] == "zhixing-mcp"
        assert "tools" in resp["result"]["capabilities"]

    def test_tools_list_response(self):
        from app.mcp.server import _handle_request
        resp = _handle_request("tools/list", {}, 2)
        assert "tools" in resp["result"]
        assert len(resp["result"]["tools"]) > 0

    def test_unknown_method(self):
        from app.mcp.server import _handle_request
        resp = _handle_request("unknown", {}, 3)
        assert "error" in resp
        assert resp["error"]["code"] == -32601


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
