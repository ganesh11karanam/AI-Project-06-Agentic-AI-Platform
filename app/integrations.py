"""Enterprise adapter interfaces; no live Oracle/OCI credentials or writes."""
from typing import Protocol


class FinanceReadAdapter(Protocol):
    async def get_invoice(self, invoice_id: str) -> dict: ...
    async def get_customer(self, customer_id: str) -> dict: ...
    async def get_payments(self, customer_id: str) -> dict: ...


class OracleFusionRESTAdapter:
    """Configuration-ready read-only Oracle Fusion REST boundary."""
    def __init__(self, base_url: str, bearer_token_provider):
        self.base_url, self.bearer_token_provider = base_url.rstrip("/"), bearer_token_provider
    async def get(self, resource: str) -> dict:
        import httpx
        token = await self.bearer_token_provider()
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(f"{self.base_url}/{resource.lstrip('/')}", headers={"Authorization":f"Bearer {token}"})
            response.raise_for_status()
            return response.json()
    async def get_invoice(self, invoice_id: str) -> dict: return await self.get(f"invoices/{invoice_id}")
    async def get_customer(self, customer_id: str) -> dict: return await self.get(f"customers/{customer_id}")
    async def get_payments(self, customer_id: str) -> dict: return await self.get(f"payments?q=CustomerId={customer_id}")


class OCIIntegrationMap:
    """Documents future mapping without creating OCI resources."""
    services = {"identity":"OCI IAM / identity domains", "gateway":"OCI API Gateway", "llm":"OCI Generative AI", "documents":"OCI Object Storage", "database":"Autonomous Database", "telemetry":"OCI Logging and Monitoring"}
