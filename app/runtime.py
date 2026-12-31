"""Composition root and app-scoped dependencies."""
from .agents import AgentRegistration, AgentRegistry, SpecialistAgent, SupervisorAgent
from .approvals import ApprovalService
from .config import Settings, settings
from .memory import MemoryService
from .orchestration import OrchestrationService
from .persistence import SQLiteStore
from .planning import DeterministicPlanner, OllamaPlanner, PlanningEngine
from .tools import build_tool_registry


class Runtime:
    def __init__(self, config: Settings = settings, store: SQLiteStore | None = None, planner: PlanningEngine | None = None):
        self.config = config
        self.store = store or SQLiteStore(config.database_path)
        self.tools, self.policy, self.demo_data = build_tool_registry(config.backend_url)
        self.agents = AgentRegistry()
        specs = [
            ("customer","Customer Agent",("customer_investigation",),"finance.customer.read",r"\b(C\d+)\b","C1001","customer_id","customer"),
            ("invoice","Invoice Agent",("invoice_investigation",),"finance.invoice.read",r"\b(INV\d+)\b","INV10025","invoice_id","invoice"),
            ("payment","Payment Agent",("payment_investigation",),"finance.payments.read",r"\b(C\d+)\b","C1001","customer_id","payment"),
            ("supplier","Supplier Investigation Agent",("supplier_investigation",),"supplier.profile.read",r"\b(S\d+)\b","S1001","supplier_id","supplier"),
            ("it_ops","Enterprise IT Operations Agent",("integration_diagnostics",),"it.integration.read",r"(?:between\s+)([\w ]+?)(?:\s+and\s+|\s+with\s+)([\w ]+)","Oracle Fusion","system_a","it_ops"),
        ]
        for aid,name,caps,tool,pattern,default,arg,kind in specs:
            agent = SpecialistAgent(aid,name,caps,tool,pattern,default,arg,kind)
            self.agents.register(AgentRegistration(aid,name,f"Read-only {name} demonstration capability",kind,caps,("investigation:execute",),(tool,)),agent)
        # The supervisor is a coordinator registration; it is used for consolidation only.
        self.supervisor = SupervisorAgent(self.agents)
        self.agents.register(AgentRegistration("supervisor","Supervisor Agent","Coordinates specialist execution","platform",("general_investigation",),("investigation:execute",),()), _SupervisorFallback())
        if planner is None:
            llm = OllamaPlanner(config.ollama_url, config.ollama_model, min(config.timeout_seconds, 4))
            planner = PlanningEngine(DeterministicPlanner(), llm)
        self.planner = planner
        self.memory = MemoryService(self.store)
        self.orchestration = OrchestrationService(self.planner,self.agents,self.supervisor,self.tools,self.policy,self.store,self.memory,config.max_iterations,config.max_tool_calls)
        self.approvals = ApprovalService(self.store)


class _SupervisorFallback:
    """Safe result for unsupported general requests; it does not inspect business data."""
    agent_id="supervisor"; name="Supervisor Agent"; capabilities=("general_investigation",)
    async def execute(self, task, investigation_id, principal, tools, policy):
        from datetime import datetime, timezone
        from .models import AgentResult, Status
        now=datetime.now(timezone.utc)
        return AgentResult(investigation_id=investigation_id,task_id=task.task_id,agent_id=self.agent_id,agent_name=self.name,status=Status.skipped,input_summary=task.objective,findings=["No specialist capability matched this request."],source="supervisor",started_at=now,completed_at=now)
