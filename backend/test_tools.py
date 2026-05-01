from app.tools.registry import tool_registry
print('Tools:', [t['name'] for t in tool_registry.list_tools()])
