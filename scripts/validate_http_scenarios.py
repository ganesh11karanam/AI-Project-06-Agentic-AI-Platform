"""Run bounded in-process HTTP scenario checks and print evidence summaries."""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

if sys.platform=="win32" and os.getenv("PROJECT06_TEST_EVENT_LOOP","selector")=="selector":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from app.api import create_app
from app.config import Settings
from app.persistence import SQLiteStore
from app.planning import DeterministicPlanner,PlanningEngine
from app.runtime import Runtime
import app.security as security


def main():
    old_tokens=security.settings.local_tokens
    security.settings.local_tokens=json.dumps({"investigator-token":{"user_id":"alice","roles":["investigator"]},"approver-token":{"user_id":"bob","roles":["approver"]}})
    try:
        db=Path(tempfile.gettempdir())/"project06_runtime_validation"/("scenario-"+uuid4().hex+".db")
        cfg=Settings(database_path=str(db),max_iterations=8,max_tool_calls=16)
        rt=Runtime(cfg,store=SQLiteStore(str(db)),planner=PlanningEngine(DeterministicPlanner()))
        report=[]
        scenarios=[
            ("supplier invoice", "Investigate why supplier invoice INV10025 has not been paid. Identify pending approvals, payment holds and missing dependencies."),
            ("overdue customer payments", "Find overdue invoices for customer C1001, identify received payments and explain outstanding balances."),
            ("supplier compliance", "Investigate supplier S1001 and identify missing compliance documents or payment blockers."),
            ("IT integration", "Investigate why integration between Oracle Fusion and the external payment application is failing."),
        ]
        with TestClient(create_app(cfg,rt)) as client:
            for name,objective in scenarios:
                response=client.post("/agent/investigations",headers={"Authorization":"Bearer investigator-token"},json={"objective":objective})
                body=response.json()
                report.append({"scenario":name,"http_status":response.status_code,"investigation_id":body.get("investigation_id"),"overall_status":body.get("status"),"plan_source":body.get("plan",{}).get("reasoning_source"),"agents":[{"agent_id":result["agent_id"],"status":result["status"],"tools_used":result["tools_used"],"source":result["source"],"findings":result["findings"],"evidence":result["evidence"],"errors":result["errors"],"execution_ms":result["execution_ms"]} for result in body.get("results",[])],"answer":body.get("answer"),"correlation_id":body.get("correlation_id")})
            approval=client.post("/approvals",headers={"Authorization":"Bearer investigator-token"},json={"action_type":"invoice_release","target":"INV10025","rationale":"Propose release after authorized review"})
            approval_id=approval.json().get("approval_id")
            decision=client.post(f"/approvals/{approval_id}/decision",headers={"Authorization":"Bearer approver-token"},json={"approve":True})
            report.append({"scenario":"human approval simulation","http_status":approval.status_code,"approval_id":approval_id,"decision_http_status":decision.status_code,"approval_status":decision.json().get("status"),"approved_by":decision.json().get("approved_by"),"financial_action_executed":False})
        print(json.dumps(report,indent=2))
    finally:
        security.settings.local_tokens=old_tokens


if __name__=="__main__": main()
