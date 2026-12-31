"""Validated deterministic and Ollama-backed planning."""
from __future__ import annotations
import json
import re
import httpx
from .models import InvestigationPlan, PlanTask


class DeterministicPlanner:
    def plan(self, objective: str, limits: dict[str, int]) -> InvestigationPlan:
        text = objective.lower()
        tasks: list[PlanTask] = []
        has_invoice_id = bool(re.search(r"\bINV\d+\b", objective, re.I))
        if has_invoice_id:
            tasks.append(PlanTask(agent_id="invoice", objective=objective, capability="invoice_investigation"))
            if "supplier" in text or "blocker" in text or "compliance" in text:
                tasks.append(PlanTask(agent_id="supplier", objective=objective, capability="supplier_investigation"))
        elif "supplier" in text or re.search(r"\bS\d+\b", objective, re.I):
            tasks.append(PlanTask(agent_id="supplier", objective=objective, capability="supplier_investigation"))
        elif "customer" in text or re.search(r"\bc\d{3,}", text):
            tasks.append(PlanTask(agent_id="customer", objective=objective, capability="customer_investigation"))
            tasks.append(PlanTask(agent_id="payment", objective=objective, capability="payment_investigation"))
        elif "integration" in text or "oracle fusion" in text or "it operations" in text:
            tasks.append(PlanTask(agent_id="it_ops", objective=objective, capability="integration_diagnostics"))
        elif "approval" in text or "release" in text:
            tasks.append(PlanTask(agent_id="invoice", objective=objective, capability="invoice_investigation"))
        if not tasks:
            tasks.append(PlanTask(agent_id="supervisor", objective=objective, capability="general_investigation"))
        return InvestigationPlan(intent="investigate", business_domain="finance_or_enterprise", tasks=tasks[:limits["max_iterations"]], reasoning_source="deterministic_fallback", limits=limits)


class OllamaPlanner:
    def __init__(self, base_url: str, model: str, timeout: float = 4, client: httpx.Client | None = None):
        self.base_url, self.model, self.timeout = base_url.rstrip("/"), model, timeout
        self.client = client or httpx.Client(timeout=timeout)

    def plan(self, objective: str, limits: dict[str, int]) -> InvestigationPlan:
        prompt = (
            "Create a concise investigation plan for the objective below. Output only one JSON object "
            "matching the supplied schema. Each task objective MUST be a plain string. Use only these agent_id values: "
            "invoice, customer, payment, supplier, it_ops. Do not invent IDs or add unrelated tasks.\nOBJECTIVE: " + objective
        )
        response = self.client.post(self.base_url + "/api/generate", json={"model": self.model, "prompt": prompt, "stream": False, "format": InvestigationPlan.model_json_schema()})
        response.raise_for_status()
        content = response.json().get("response", "")
        parsed = json.loads(content)
        parsed["reasoning_source"] = "ollama:" + self.model
        parsed["limits"] = limits
        parsed["tasks"] = parsed.get("tasks", [])[:limits["max_iterations"]]
        return InvestigationPlan.model_validate(parsed)


class PlanningEngine:
    ALLOWED = {"invoice", "customer", "payment", "supplier", "it_ops", "supervisor"}
    CAPABILITIES = {"invoice":"invoice_investigation","customer":"customer_investigation","payment":"payment_investigation","supplier":"supplier_investigation","it_ops":"integration_diagnostics","supervisor":"general_investigation"}

    def __init__(self, deterministic: DeterministicPlanner, llm: OllamaPlanner | None = None):
        self.deterministic, self.llm = deterministic, llm

    def create_plan(self, objective: str, limits: dict[str, int]) -> InvestigationPlan:
        if self.llm:
            try:
                plan = self.llm.plan(objective, limits)
                if all(task.agent_id in self.ALLOWED for task in plan.tasks) and plan.tasks:
                    required=self.deterministic.plan(objective,limits).tasks
                    # For known workflows, specialists must come from deterministic
                    # objective routing. The LLM cannot add unrelated business agents
                    # or change the objective passed to a specialist.
                    if [task.agent_id for task in required] != ["supervisor"]:
                        model_by_agent={task.agent_id:task for task in plan.tasks}
                        required_ids={task.agent_id for task in required}
                        selected=[]
                        for expected in required:
                            model_task=model_by_agent.get(expected.agent_id)
                            if model_task is None:
                                selected.append(expected)
                            else:
                                selected.append(expected.model_copy(update={"task_id":model_task.task_id}))
                        source=plan.reasoning_source
                        if len(selected)>len(plan.tasks) or any(agent_id not in model_by_agent for agent_id in required_ids):
                            source += "+deterministic_coverage"
                        if any(agent_id not in required_ids for agent_id in model_by_agent):
                            source += "+deterministic_scope"
                        plan=plan.model_copy(update={"tasks":selected[:limits["max_iterations"]],"reasoning_source":source})
                    normalized=[]
                    changed=False
                    for task in plan.tasks:
                        expected=self.CAPABILITIES.get(task.agent_id)
                        if expected and task.capability!=expected:
                            task=task.model_copy(update={"capability":expected})
                            changed=True
                        normalized.append(task)
                    if changed:
                        plan=plan.model_copy(update={"tasks":normalized,"reasoning_source":plan.reasoning_source+"+capability_normalized"})
                    return plan
            except Exception:
                pass
        return self.deterministic.plan(objective, limits)
