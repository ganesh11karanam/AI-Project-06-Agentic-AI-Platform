import pytest
import httpx
from app.approvals import ApprovalService
from app.models import ApprovalRequest, InvestigationPlan
from app.planning import DeterministicPlanner, OllamaPlanner, PlanningEngine
from app.rag import DemoRAGAdapter, Project04Adapter
from app.security import Principal, ROLE_PERMISSIONS
from app.tools import PolicyEngine, ToolSpec

def principal(user, role):
    return Principal(user,(role,),frozenset(ROLE_PERMISSIONS[role]))

def test_runtime_registers_all_agents(runtime):
    assert {a.agent_id for a in runtime.agents.list()}=={"supervisor","customer","invoice","payment","supplier","it_ops"}
    assert runtime.agents.by_capability("supplier_investigation")[0].agent_id=="supplier"

def test_agent_registry_rejects_duplicate_and_resolves(runtime):
    invoice=runtime.agents.get("invoice")
    assert invoice.name=="Invoice Agent"
    reg=runtime.agents.list()[0]
    with pytest.raises(ValueError): runtime.agents.register(reg,invoice)
    with pytest.raises(KeyError): runtime.agents.get("missing")

def test_deterministic_plans_cover_demo_scenarios():
    planner=DeterministicPlanner(); limits={"max_iterations":8,"max_tool_calls":16}
    assert [t.agent_id for t in planner.plan("Investigate supplier invoice INV10025",limits).tasks]==["invoice","supplier"]
    assert [t.agent_id for t in planner.plan("Find overdue invoices for customer C1001",limits).tasks]==["customer","payment"]
    assert planner.plan("Investigate supplier S1001",limits).tasks[0].agent_id=="supplier"
    assert planner.plan("Oracle Fusion integration failing",limits).tasks[0].agent_id=="it_ops"

def test_plan_pydantic_validation_and_limits():
    plan=PlanningEngine(DeterministicPlanner()).create_plan("Investigate invoice INV10025",{"max_iterations":1,"max_tool_calls":16})
    assert isinstance(plan,InvestigationPlan) and len(plan.tasks)==1
    with pytest.raises(Exception): InvestigationPlan.model_validate({"tasks":"invalid"})

def test_ollama_invalid_response_uses_deterministic_fallback():
    client=httpx.Client(transport=httpx.MockTransport(lambda request:httpx.Response(200,json={"response":"not json"})))
    llm=OllamaPlanner("http://ollama.test","qwen2.5:0.5b",client=client)
    plan=PlanningEngine(DeterministicPlanner(),llm).create_plan("Investigate invoice INV10025",{"max_iterations":8,"max_tool_calls":16})
    assert plan.reasoning_source=="deterministic_fallback"
    assert plan.tasks[0].agent_id=="invoice"

def test_valid_llm_plan_gets_missing_deterministic_specialist_coverage_and_capability_normalization():
    response={"intent":"investigate","business_domain":"finance","tasks":[{"agent_id":"invoice","objective":"Inspect INV10025","capability":"Invoice"}]}
    client=httpx.Client(transport=httpx.MockTransport(lambda request:httpx.Response(200,json={"response":__import__("json").dumps(response)})))
    llm=OllamaPlanner("http://ollama.test","qwen2.5:0.5b",client=client)
    plan=PlanningEngine(DeterministicPlanner(),llm).create_plan("Investigate supplier invoice INV10025 and missing compliance dependencies",{"max_iterations":8,"max_tool_calls":16})
    assert [task.agent_id for task in plan.tasks]==["invoice","supplier"]
    assert "+deterministic_coverage" in plan.reasoning_source
    assert plan.tasks[0].capability=="invoice_investigation"

def test_llm_cannot_add_unrelated_specialist_or_change_specialist_objective():
    response={"intent":"investigate","business_domain":"finance","tasks":[{"agent_id":"invoice","objective":"Inspect invoice fields","capability":"Invoice"},{"agent_id":"payment","objective":"Inspect payment details","capability":"payment_investigation"}]}
    client=httpx.Client(transport=httpx.MockTransport(lambda request:httpx.Response(200,json={"response":__import__("json").dumps(response)})))
    plan=PlanningEngine(DeterministicPlanner(),OllamaPlanner("http://ollama.test","qwen2.5:0.5b",client=client)).create_plan("Investigate supplier invoice INV10025 and missing compliance dependencies",{"max_iterations":8,"max_tool_calls":16})
    assert [task.agent_id for task in plan.tasks]==["invoice","supplier"]
    assert all(task.objective.startswith("Investigate supplier invoice INV10025") for task in plan.tasks)
    assert "+deterministic_scope" in plan.reasoning_source

def test_ollama_timeout_uses_deterministic_fallback():
    def timeout(request): raise httpx.ReadTimeout("deliberate test timeout",request=request)
    client=httpx.Client(transport=httpx.MockTransport(timeout))
    llm=OllamaPlanner("http://ollama.test","qwen2.5:0.5b",client=client)
    plan=PlanningEngine(DeterministicPlanner(),llm).create_plan("Investigate supplier S1001",{"max_iterations":8,"max_tool_calls":16})
    assert plan.reasoning_source=="deterministic_fallback"
    assert plan.tasks[0].agent_id=="supplier"

def test_policy_denies_write_risk_even_with_admin_permission():
    policy=PolicyEngine(); spec=ToolSpec("pay.release","Release payment","write","finance",(),risk="write",idempotent=False)
    with pytest.raises(PermissionError): policy.authorize(principal("admin","admin"),spec)

def test_tool_registry_exposes_only_read_tools(runtime):
    specs=runtime.tools.list()
    assert specs and all(spec.risk=="read" for spec in specs)
    assert all(spec.idempotent for spec in specs)

def test_approval_requires_distinct_authorized_human_and_blocks_replay(runtime):
    service=ApprovalService(runtime.store)
    request=service.request(ApprovalRequest(action_type="invoice_release",target="INV10025",rationale="Review complete"),principal("alice","investigator"))
    assert request.status.value=="pending"
    with pytest.raises(PermissionError): service.decide(request.approval_id,True,principal("alice","approver"))
    approved=service.decide(request.approval_id,True,principal("bob","approver"))
    assert approved.status.value=="approved" and approved.approved_by=="bob"
    with pytest.raises(ValueError): service.decide(request.approval_id,True,principal("carol","approver"))

def test_sqlite_investigation_and_memory_are_owner_scoped(runtime):
    body={"investigation_id":"i-1","user_id":"alice","created_at":"2026-12-27T00:00:00+00:00","status":"completed"}
    runtime.store.save_investigation(body)
    assert runtime.store.get_investigation("i-1","alice")==body
    assert runtime.store.get_investigation("i-1","bob") is None
    runtime.memory.remember("alice","i-1","summary",{"x":1})
    assert runtime.memory.recall("alice","i-1")[0]["body"]=={"x":1}
    assert runtime.memory.recall("bob","i-1")==[]

def test_rag_adapter_labels_knowledge_not_transaction_proof():
    result=DemoRAGAdapter().retrieve("invoice release policy")
    assert result.source_type=="simulated_knowledge" and "not proof" in result.answer
    wrapped=Project04Adapter(lambda q:{"answer":"policy","sources":[{"id":"doc-1"}]})
    assert wrapped.retrieve("x").sources==[{"id":"doc-1"}]

def test_openapi_contract_is_defined(app):
    paths=app.openapi()["paths"]
    assert "/agent/investigations" in paths and "/approvals/{approval_id}/decision" in paths
    assert "/health" in paths
