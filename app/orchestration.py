"""Sequential bounded orchestration preserving completed findings on partial failure."""
from datetime import datetime, timezone
from uuid import uuid4
from .agents import AgentRegistry, SupervisorAgent
from .memory import MemoryService
from .models import Investigation, InvestigationRequest, Status
from .observability import correlation_id_var, emit
from .persistence import SQLiteStore
from .planning import PlanningEngine
from .tools import PolicyEngine, ToolRegistry


class OrchestrationService:
    def __init__(self, planner: PlanningEngine, agents: AgentRegistry, supervisor: SupervisorAgent, tools: ToolRegistry, policy: PolicyEngine, store: SQLiteStore, memory: MemoryService, max_iterations: int = 8, max_tool_calls: int = 16):
        self.planner, self.agents, self.supervisor, self.tools, self.policy = planner, agents, supervisor, tools, policy
        self.store, self.memory = store, memory
        self.limits = {"max_iterations": max_iterations, "max_tool_calls": max_tool_calls}

    async def investigate(self, request: InvestigationRequest, principal) -> Investigation:
        investigation_id, correlation_id = str(uuid4()), correlation_id_var.get()
        created = datetime.now(timezone.utc)
        plan = self.planner.create_plan(request.objective, self.limits)
        results = []
        task_limit=min(self.limits["max_iterations"],self.limits["max_tool_calls"])
        for task in plan.tasks[:task_limit]:
            try:
                agent = self.agents.get(task.agent_id)
                result = await agent.execute(task, investigation_id, principal, self.tools, self.policy)
            except Exception as exc:
                from .models import AgentResult
                result = AgentResult(investigation_id=investigation_id, task_id=task.task_id, agent_id=task.agent_id, agent_name=task.agent_id, status=Status.failed, input_summary=task.objective[:300], errors=[{"code":"execution_failure","message":str(exc)}], source="orchestrator", started_at=datetime.now(timezone.utc), completed_at=datetime.now(timezone.utc))
            results.append(result)
            emit("agent.execution", investigation_id=investigation_id, task_id=task.task_id, agent_id=task.agent_id, status=result.status.value, execution_ms=result.execution_ms)
        successful = any(result.status == Status.completed for result in results)
        failed = any(result.status in {Status.failed, Status.blocked} for result in results)
        overall = Status.partial if successful and failed else Status.completed if successful else Status.failed
        investigation = Investigation(investigation_id=investigation_id, correlation_id=correlation_id, user_id=principal.user_id, objective=request.objective, status=overall, plan=plan, results=results, answer=self.supervisor.consolidate(results), created_at=created, completed_at=datetime.now(timezone.utc))
        body = investigation.model_dump(mode="json")
        self.store.save_investigation(body)
        self.memory.remember(principal.user_id, investigation_id, "investigation_summary", {"objective":request.objective,"status":overall.value,"findings":[f for r in results for f in r.findings]})
        self.store.audit(principal.user_id, "investigation.completed", investigation_id, correlation_id, datetime.now(timezone.utc).isoformat(), {"status":overall.value,"agent_count":len(results)})
        emit("investigation.completed", investigation_id=investigation_id, status=overall.value, agent_count=len(results))
        return investigation
