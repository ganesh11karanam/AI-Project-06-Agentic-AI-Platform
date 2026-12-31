"""Tool contracts, deterministic policy, simulated enterprise tools, and REST adapter."""
from __future__ import annotations
import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable
import httpx
from .models import ErrorCategory, PlatformError, Status, ToolResult
from .observability import emit


@dataclass(frozen=True)
class ToolSpec:
    tool_id: str
    name: str
    description: str
    category: str
    required_permissions: tuple[str, ...]
    input_schema: dict = field(default_factory=lambda: {"type":"object"})
    output_schema: dict = field(default_factory=lambda: {"type":"object"})
    timeout_seconds: float = 8
    retry_count: int = 1
    idempotent: bool = True
    risk: str = "read"
    available: bool = True


class PolicyEngine:
    def authorize(self, principal, spec: ToolSpec) -> None:
        if spec.risk != "read":
            raise PermissionError("Agent platform has no enabled financial write tools")
        missing = set(spec.required_permissions) - set(principal.permissions)
        if missing:
            raise PermissionError("Tool permission denied")

    def approval_required(self, action_type: str) -> bool:
        return action_type in {"invoice_release", "payment_release", "financial_modification"}


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, tuple[ToolSpec, Callable[..., Awaitable[dict]]]] = {}

    def register(self, spec: ToolSpec, handler: Callable[..., Awaitable[dict]]) -> None:
        if spec.tool_id in self._tools:
            raise ValueError(f"Tool already registered: {spec.tool_id}")
        self._tools[spec.tool_id] = (spec, handler)

    def list(self) -> list[ToolSpec]:
        return [x[0] for x in self._tools.values()]

    async def invoke(self, tool_id: str, args: dict, principal, policy: PolicyEngine) -> ToolResult:
        if tool_id not in self._tools:
            raise KeyError(tool_id)
        spec, handler = self._tools[tool_id]
        policy.authorize(principal, spec)
        started = time.perf_counter()
        retries = 0
        try:
            while True:
                try:
                    data = await asyncio.wait_for(handler(**args), timeout=spec.timeout_seconds)
                    break
                except Exception:
                    if retries >= spec.retry_count or not spec.idempotent:
                        raise
                    retries += 1
            duration = round((time.perf_counter() - started) * 1000)
            emit("tool.completed", tool_id=tool_id, duration_ms=duration, retries=retries)
            return ToolResult(tool_id=tool_id, status=Status.completed, data=data, source=spec.category, duration_ms=duration, retries=retries)
        except Exception as exc:
            duration = round((time.perf_counter() - started) * 1000)
            emit("tool.failed", tool_id=tool_id, duration_ms=duration, error_type=type(exc).__name__)
            return ToolResult(tool_id=tool_id, status=Status.failed, source=spec.category, duration_ms=duration, retries=retries, error=PlatformError(category=ErrorCategory.technical, code="tool_failed", message=str(exc), retryable=False))


class EnterpriseRESTClient:
    """Read-only REST client. Retries only HTTP GET requests."""
    def __init__(self, base_url: str, timeout: float = 5, retries: int = 1, client: httpx.Client | None = None):
        self.base_url, self.timeout, self.retries = base_url.rstrip("/"), timeout, retries
        self.client = client or httpx.Client(timeout=timeout)

    def get(self, path: str, token: str | None = None) -> dict:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        last = None
        for attempt in range(self.retries + 1):
            try:
                response = self.client.get(f"{self.base_url}/{path.lstrip('/')}", headers=headers)
                response.raise_for_status()
                return response.json()
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last = exc
                if attempt == self.retries:
                    raise
        raise last  # pragma: no cover


class SimulatedEnterprise:
    """Deterministic demo records; never presented as live Fusion data."""
    invoices = {
        "INV10025": {"invoice_id": "INV10025", "supplier_id": "S1001", "amount": "1250.00", "currency": "USD", "status": "on_hold", "due_date": "2026-10-15", "hold": "Missing tax compliance document", "approval": "pending"},
        "INV10026": {"invoice_id": "INV10026", "supplier_id": "S1001", "amount": "800.00", "currency": "USD", "status": "approved", "due_date": "2026-09-15", "hold": None, "approval": "approved"},
    }
    customers = {"C1001": {"customer_id": "C1001", "name": "Northwind Components (simulated)", "active": True}}

    async def invoice(self, invoice_id: str) -> dict:
        if invoice_id not in self.invoices:
            raise KeyError(f"Invoice {invoice_id} not found in simulated records")
        return {"simulation": True, "record": self.invoices[invoice_id]}

    async def customer(self, customer_id: str) -> dict:
        if customer_id not in self.customers:
            return {"simulation": True, "record": None}
        return {"simulation": True, "record": self.customers[customer_id]}

    async def supplier(self, supplier_id: str) -> dict:
        return {"simulation": True, "record": {"supplier_id": supplier_id, "compliance_documents": ["bank_letter"], "missing_documents": ["tax_compliance_certificate"], "payment_blocker": "tax_compliance_certificate missing"}}

    async def it_status(self, system_a: str, system_b: str) -> dict:
        return {"simulation": True, "system_a": system_a, "system_b": system_b, "status": "degraded", "last_success": "2026-12-26T23:40:00Z", "error": "simulated OAuth token renewal timeout", "recommendation": "Check client credential expiry and token endpoint reachability"}

    async def payments(self, customer_id: str) -> dict:
        return {"simulation": True, "customer_id": customer_id, "payments": [{"payment_id": "PAY-SIM-01", "amount": "400.00", "invoice_reference": "INV-C1001-A", "status": "received"}]}


def build_tool_registry(backend_url: str) -> tuple[ToolRegistry, PolicyEngine, SimulatedEnterprise]:
    registry, policy, data = ToolRegistry(), PolicyEngine(), SimulatedEnterprise()
    specs = [
        (ToolSpec("finance.invoice.read", "Read invoice", "Read invoice by ID", "simulated-finance", ("investigation:execute",)), data.invoice),
        (ToolSpec("finance.customer.read", "Read customer", "Read customer by ID", "simulated-finance", ("investigation:execute",)), data.customer),
        (ToolSpec("finance.payments.read", "Read customer payments", "Read received payments", "simulated-finance", ("investigation:execute",)), data.payments),
        (ToolSpec("supplier.profile.read", "Read supplier profile", "Read simulated compliance profile", "simulated-supplier", ("investigation:execute",)), data.supplier),
        (ToolSpec("it.integration.read", "Read integration health", "Read simulated integration health", "simulated-itops", ("investigation:execute",)), data.it_status),
    ]
    for spec, handler in specs:
        registry.register(spec, handler)
    # The REST adapter is available to inject/configure against Project 05, but has no write operation.
    return registry, policy, data
