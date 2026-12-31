"""Agent contracts, dynamic registry, and demonstration specialist agents."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
import re
import time
from typing import Protocol
from uuid import uuid4
from .models import AgentResult, Evidence, PlanTask, Status
from .tools import PolicyEngine, ToolRegistry


class Agent(Protocol):
    agent_id: str
    name: str
    capabilities: tuple[str, ...]
    async def execute(self, task: PlanTask, investigation_id: str, principal, tools: ToolRegistry, policy: PolicyEngine) -> AgentResult: ...


@dataclass(frozen=True)
class AgentRegistration:
    agent_id: str
    name: str
    description: str
    business_domain: str
    capabilities: tuple[str, ...]
    required_permissions: tuple[str, ...]
    available_tools: tuple[str, ...]
    input_schema: dict = field(default_factory=lambda: {"type":"object"})
    output_schema: dict = field(default_factory=lambda: {"type":"object"})
    version: str = "1.0.0"
    status: str = "active"
    max_execution_seconds: int = 10
    max_tool_calls: int = 4


class AgentRegistry:
    def __init__(self): self._agents: dict[str, tuple[AgentRegistration, Agent]] = {}
    def register(self, registration: AgentRegistration, agent: Agent) -> None:
        if registration.agent_id in self._agents: raise ValueError("Agent ID already registered")
        self._agents[registration.agent_id] = (registration, agent)
    def list(self) -> list[AgentRegistration]: return [x[0] for x in self._agents.values()]
    def get(self, agent_id: str) -> Agent:
        if agent_id not in self._agents: raise KeyError(agent_id)
        return self._agents[agent_id][1]
    def by_capability(self, capability: str) -> list[AgentRegistration]: return [r for r, _ in self._agents.values() if capability in r.capabilities]


def extract(pattern: str, text: str, default: str = "") -> str:
    match = re.search(pattern, text, re.I)
    return match.group(1) if match else default


class SpecialistAgent:
    def __init__(self, agent_id: str, name: str, capabilities: tuple[str, ...], tool_id: str, id_pattern: str, default_id: str, arg_name: str, kind: str):
        self.agent_id, self.name, self.capabilities = agent_id, name, capabilities
        self.tool_id, self.id_pattern, self.default_id, self.arg_name, self.kind = tool_id, id_pattern, default_id, arg_name, kind

    async def execute(self, task: PlanTask, investigation_id: str, principal, tools: ToolRegistry, policy: PolicyEngine) -> AgentResult:
        started = datetime.now(timezone.utc); timer = time.perf_counter(); task_id = task.task_id
        entity_id = extract(self.id_pattern, task.objective, self.default_id)
        try:
            if self.kind == "it_ops":
                match=re.search(self.id_pattern,task.objective,re.I)
                args={"system_a":match.group(1).strip(),"system_b":match.group(2).strip()} if match else {"system_a":"Oracle Fusion","system_b":"payment application"}
            else:
                args={self.arg_name: entity_id}
            result = await tools.invoke(self.tool_id, args, principal, policy)
            findings = self.summarize(result.data)
            return AgentResult(investigation_id=investigation_id, task_id=task_id, agent_id=self.agent_id, agent_name=self.name, status=result.status, input_summary=task.objective[:300], data=result.data, findings=findings, evidence=[Evidence(source=result.source, reference=entity_id, kind="simulated_record", verified=False)], tools_used=[self.tool_id], source=result.source, errors=[result.error.model_dump() for _ in [0] if result.error], started_at=started, completed_at=datetime.now(timezone.utc), execution_ms=round((time.perf_counter()-timer)*1000))
        except Exception as exc:
            return AgentResult(investigation_id=investigation_id, task_id=task_id, agent_id=self.agent_id, agent_name=self.name, status=Status.failed, input_summary=task.objective[:300], tools_used=[self.tool_id], errors=[{"code":"agent_failed","message":str(exc)}], source="tool", started_at=started, completed_at=datetime.now(timezone.utc), execution_ms=round((time.perf_counter()-timer)*1000))

    def summarize(self, data: dict) -> list[str]:
        record = data.get("record") or data
        if self.agent_id == "invoice":
            if record.get("hold"): return [f"Invoice {record.get('invoice_id')} is {record.get('status')}; hold: {record['hold']}.", f"Approval status is {record.get('approval')}."]
            return [f"Invoice record reviewed: {record.get('invoice_id', 'not found')}"]
        if self.agent_id == "supplier": return [f"Missing compliance documents: {', '.join(record.get('missing_documents', [])) or 'none'}.", f"Payment blocker: {record.get('payment_blocker') or 'none'}."]
        if self.agent_id == "it_ops": return [f"Integration status is {record.get('status') or data.get('status')}.", f"Recommendation: {record.get('recommendation') or data.get('recommendation')}"]
        if self.agent_id == "payment": return [f"Found {len(data.get('payments', []))} simulated received payment(s)."]
        return ["Customer status was retrieved from the simulated enterprise service."]


class SupervisorAgent:
    """Coordinates plan execution and summarizes evidence; never calculates finance."""
    def __init__(self, registry: AgentRegistry): self.registry = registry
    def consolidate(self, results: list[AgentResult]) -> str:
        lines = [finding for result in results for finding in result.findings]
        errors = [e.get("message", "Agent failed") for result in results for e in result.errors]
        answer = " ".join(lines) if lines else "No verified enterprise findings were returned."
        if errors: answer += " Partial investigation: " + "; ".join(errors)
        return answer + " Sources are simulated demo services unless a result identifies another source."
