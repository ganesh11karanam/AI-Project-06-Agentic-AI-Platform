"""Real official-SDK MCP tests over its in-process memory transport."""
import asyncio
import json
import pytest
from app.mcp_client import call_registered_tool, local_session


def test_mcp_tool_discovery_schema_and_invocation():
    async def run():
        async with local_session() as session:
            listed=await session.list_tools()
            tool=next(item for item in listed.tools if item.name=="get_invoice")
            assert "invoice_id" in tool.inputSchema.get("properties",{})
            response=await session.call_tool("get_invoice",{"invoice_id":"INV10025"})
            assert response.isError is False
            body=json.loads(response.content[0].text)
            assert body["invoice_id"]=="INV10025" and body["simulation"] is True
    asyncio.run(run())


def test_mcp_resource_discovery_and_retrieval():
    async def run():
        async with local_session() as session:
            listed=await session.list_resources()
            resource=next(item for item in listed.resources if str(item.uri)=="enterprise://demo/policy/ap-release")
            result=await session.read_resource(resource.uri)
            assert "Simulated policy" in result.contents[0].text
    asyncio.run(run())


def test_mcp_invalid_tool_is_rejected():
    async def run():
        async with local_session() as session:
            with pytest.raises(ValueError,match="not registered"):
                await call_registered_tool(session,"tool_does_not_exist",{})
    asyncio.run(run())


def test_mcp_server_returns_error_for_unknown_tool_name():
    async def run():
        async with local_session() as session:
            result=await session.call_tool("tool_does_not_exist",{})
            assert result.isError is True
            assert "Unknown tool" in result.content[0].text
    asyncio.run(run())


def test_mcp_invalid_tool_input_schema_is_rejected():
    async def run():
        async with local_session() as session:
            result=await session.call_tool("get_invoice",{})
            assert result.isError is True
    asyncio.run(run())
