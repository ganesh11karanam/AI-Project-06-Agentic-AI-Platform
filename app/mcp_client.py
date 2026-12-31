"""MCP client helpers built on official MCP SDK ClientSession contracts."""
from contextlib import asynccontextmanager
from mcp.shared.memory import create_connected_server_and_client_session
from .mcp_server import mcp


@asynccontextmanager
async def local_session():
    async with create_connected_server_and_client_session(mcp) as session:
        yield session


async def discover_and_call_invoice(invoice_id: str) -> dict:
    async with local_session() as session:
        tools = await session.list_tools()
        if not any(tool.name == "get_invoice" for tool in tools.tools):
            raise RuntimeError("MCP invoice tool not available")
        result = await call_registered_tool(session,"get_invoice",{"invoice_id":invoice_id})
        return {"tools": [tool.name for tool in tools.tools], "content": [getattr(item, "text", "") for item in result.content], "is_error": result.isError}


async def call_registered_tool(session, name: str, arguments: dict):
    """Enforce local discovery before invocation; MCP server is not an auth boundary."""
    listed=await session.list_tools()
    if not any(tool.name==name for tool in listed.tools):
        raise ValueError(f"MCP tool is not registered: {name}")
    return await session.call_tool(name,arguments)


async def discover_and_read_policy() -> dict:
    async with local_session() as session:
        resources=await session.list_resources()
        selected=next((resource for resource in resources.resources if str(resource.uri)=="enterprise://demo/policy/ap-release"),None)
        if selected is None: raise RuntimeError("MCP policy resource not available")
        contents=await session.read_resource(selected.uri)
        return {"resources":[str(item.uri) for item in resources.resources],"content":[getattr(item,"text","") for item in contents.contents]}
