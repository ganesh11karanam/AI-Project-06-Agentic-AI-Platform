"""Official MCP SDK server exposing a small, controlled read-only tool surface."""
from mcp.server.fastmcp import FastMCP

mcp = FastMCP(name="project06-enterprise-tools", instructions="Read-only simulated enterprise tools. Responses identify simulated data.")

@mcp.tool()
async def get_invoice(invoice_id: str) -> dict:
    """Retrieve an explicitly simulated invoice record by invoice ID."""
    records = {"INV10025": {"invoice_id":"INV10025","amount":"1250.00","currency":"USD","status":"on_hold","hold":"Missing tax compliance document","simulation":True}}
    if invoice_id not in records: return {"found":False,"simulation":True}
    return {"found":True, **records[invoice_id]}

@mcp.resource("enterprise://demo/policy/ap-release")
def ap_release_policy() -> str:
    """Simulated AP policy reference; not transaction evidence."""
    return "Simulated policy: verify required compliance documents and authorized approval before an invoice release."

if __name__ == "__main__":
    mcp.run()
