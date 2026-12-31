"""HTTP integration tests through FastAPI TestClient; no persistent server needed."""
from app.config import Settings
from app.persistence import SQLiteStore
from app.planning import DeterministicPlanner, PlanningEngine
from app.runtime import Runtime
from app.api import create_app
from fastapi.testclient import TestClient


def test_health_status_registry_and_correlation(client):
    health=client.get("/health",headers={"X-Correlation-ID":"corr-health-01"})
    assert health.status_code==200
    assert health.json()["status"]=="healthy"
    assert health.headers["X-Correlation-ID"]=="corr-health-01"
    headers={"Authorization":"Bearer investigator-token"}
    status=client.get("/platform/status",headers=headers)
    agents=client.get("/agents",headers=headers)
    tools=client.get("/tools",headers=headers)
    assert status.status_code==200 and status.json()["agents"]==6
    assert agents.status_code==200
    assert {agent["agent_id"] for agent in agents.json()["agents"]}=={"supervisor","customer","invoice","payment","supplier","it_ops"}
    assert tools.status_code==200 and all(tool["risk"]=="read" for tool in tools.json()["tools"])


def test_authentication_and_authorization_status_codes(client):
    assert client.get("/agents").status_code==401
    assert client.get("/agents",headers={"Authorization":"Bearer bad-token"}).status_code==401
    assert client.post("/agent/investigations",headers={"Authorization":"Bearer viewer-token"},json={"objective":"Investigate invoice INV10025"}).status_code==403
    assert client.post("/approvals",headers={"Authorization":"Bearer viewer-token"},json={"action_type":"invoice_release","target":"INV10025","rationale":"review"}).status_code==403


def test_invoice_and_supplier_investigation_http(client):
    response=client.post("/agent/investigations",headers={"Authorization":"Bearer investigator-token","X-Correlation-ID":"corr-invoice-01"},json={"objective":"Investigate why supplier invoice INV10025 has not been paid. Identify pending approvals, payment holds and missing dependencies."})
    assert response.status_code==200, response.text
    body=response.json()
    assert body["status"]=="completed"
    assert [r["agent_id"] for r in body["results"]]==["invoice","supplier"]
    assert [r["tools_used"][0] for r in body["results"]]==["finance.invoice.read","supplier.profile.read"]
    assert all(r["data"]["simulation"] is True for r in body["results"])
    assert "Missing tax compliance document" in body["answer"]
    assert body["correlation_id"]=="corr-invoice-01"
    assert response.headers["X-Correlation-ID"]=="corr-invoice-01"


def test_overdue_customer_and_payment_investigation_http(client):
    response=client.post("/agent/investigations",headers={"Authorization":"Bearer investigator-token"},json={"objective":"Find overdue invoices for customer C1001, identify received payments and explain outstanding balances."})
    assert response.status_code==200, response.text
    body=response.json()
    assert [r["agent_id"] for r in body["results"]]==["customer","payment"]
    assert body["results"][1]["data"]["payments"][0]["amount"]=="400.00"
    assert "simulated" in body["answer"]


def test_supplier_and_it_ops_investigations_http(client):
    supplier=client.post("/agent/investigations",headers={"Authorization":"Bearer investigator-token"},json={"objective":"Investigate supplier S1001 and identify missing compliance documents or payment blockers."})
    assert supplier.status_code==200, supplier.text
    assert supplier.json()["results"][0]["agent_id"]=="supplier"
    assert "tax_compliance_certificate" in supplier.json()["answer"]
    itops=client.post("/agent/investigations",headers={"Authorization":"Bearer investigator-token"},json={"objective":"Investigate why integration between Oracle Fusion and the external payment application is failing."})
    assert itops.status_code==200, itops.text
    result=itops.json()["results"][0]
    assert result["agent_id"]=="it_ops"
    assert result["data"]["simulation"] is True
    assert result["data"]["status"]=="degraded"


def test_investigation_retrieval_owner_isolation_and_restart(client,runtime,monkeypatch):
    created=client.post("/agent/investigations",headers={"Authorization":"Bearer investigator-token"},json={"objective":"Investigate invoice INV10025"})
    assert created.status_code==200, created.text
    investigation_id=created.json()["investigation_id"]
    assert client.get(f"/agent/investigations/{investigation_id}",headers={"Authorization":"Bearer investigator-token"}).status_code==200
    assert client.get(f"/agent/investigations/{investigation_id}",headers={"Authorization":"Bearer viewer-token"}).status_code==404

    # Recompose a new app/runtime against the same SQLite file to verify persistence.
    reopened=Runtime(runtime.config,store=SQLiteStore(runtime.config.database_path),planner=PlanningEngine(DeterministicPlanner()))
    with TestClient(create_app(runtime.config,reopened)) as restarted:
        response=restarted.get(f"/agent/investigations/{investigation_id}",headers={"Authorization":"Bearer investigator-token"})
        assert response.status_code==200
        assert response.json()["investigation_id"]==investigation_id
    audit=runtime.store.list_audit(investigation_id)
    assert audit and audit[-1]["actor"]=="alice"


def test_audit_contains_correlation_and_authenticated_identity(client,runtime):
    response=client.post("/agent/investigations",headers={"Authorization":"Bearer investigator-token","X-Correlation-ID":"corr-audit-22"},json={"objective":"Investigate invoice INV10025"})
    assert response.status_code==200, response.text
    events=runtime.store.list_audit(response.json()["investigation_id"])
    assert events[-1]["actor"]=="alice"
    assert events[-1]["correlation_id"]=="corr-audit-22"


def test_approval_permission_identity_owner_and_replay(client):
    proposed=client.post("/approvals",headers={"Authorization":"Bearer investigator-token"},json={"action_type":"invoice_release","target":"INV10025","rationale":"Documents verified","approved_by":"attacker"})
    assert proposed.status_code==201, proposed.text
    approval=proposed.json(); approval_id=approval["approval_id"]
    assert approval["requested_by"]=="alice"
    assert approval["approved_by"] is None
    assert client.get(f"/approvals/{approval_id}",headers={"Authorization":"Bearer viewer-token"}).status_code==403
    assert client.post(f"/approvals/{approval_id}/decision",headers={"Authorization":"Bearer investigator-token"},json={"approve":True}).status_code==403
    approved=client.post(f"/approvals/{approval_id}/decision",headers={"Authorization":"Bearer approver-token"},json={"approve":True})
    assert approved.status_code==200 and approved.json()["approved_by"]=="bob"
    assert client.post(f"/approvals/{approval_id}/decision",headers={"Authorization":"Bearer approver-token"},json={"approve":True}).status_code==409
    assert client.post(f"/approvals/{approval_id}/decision",headers={"Authorization":"Bearer approver-token"},json={"approve":True,"approved_by":"bob"}).status_code==422

