"""
MCP Server

通过 MCP 协议暴露 Tool Registry 中的工具。

启动方式：
    cd backend
    python -m app.mcp.server
"""

import json
import sys
import logging

logging.basicConfig(level=logging.INFO, stream=sys.stderr)
logger = logging.getLogger("mcp_server")

from .tool_adapter import mcp_tool_adapter


def run_stdio_server():
    """
    以 stdio JSON-RPC 模式运行 MCP Server。

    支持：
    - initialize → 返回 server info
    - tools/list → 列出可用工具
    - tools/call → 调用工具
    """
    logger.info("MCP Server starting (stdio mode)")

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue

        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            logger.warning(f"Invalid JSON: {line[:100]}")
            continue

        method = request.get("method", "")
        req_id = request.get("id")
        params = request.get("params", {})

        response = _handle_request(method, params, req_id)
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()


def _handle_request(method: str, params: dict, req_id):
    """处理 JSON-RPC 请求。"""
    if method == "initialize":
        return _jsonrpc_result(req_id, {
            "protocolVersion": "2024-11-05",
            "serverInfo": {
                "name": "zhixing-mcp",
                "version": "1.0.0",
            },
            "capabilities": {
                "tools": {},
            },
        })

    elif method == "notifications/initialized":
        return None  # No response for notifications

    elif method == "tools/list":
        tools = mcp_tool_adapter.list_tools()
        return _jsonrpc_result(req_id, {"tools": tools})

    elif method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments", {})
        result = mcp_tool_adapter.call_tool(tool_name, arguments)
        return _jsonrpc_result(req_id, {
            "content": [
                {"type": "text", "text": json.dumps(result, ensure_ascii=False)}
            ],
            "isError": not result.get("success", False),
        })

    else:
        return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")


def _jsonrpc_result(req_id, result):
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id, code, message):
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


if __name__ == "__main__":
    run_stdio_server()
