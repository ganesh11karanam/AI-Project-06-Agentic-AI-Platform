"""FastAPI experience layer with owner-scoped investigation retrieval."""
from uuid import uuid4
from fastapi import Depends, FastAPI, HTTPException, Request
from .approvals import ApprovalService
from .config import Settings, settings
from .models import ApprovalRequest, Investigation, InvestigationRequest
from .observability import correlation_id_var, emit, new_correlation_id
from .runtime import Runtime
from .security import Principal, require


def create_app(config: Settings = settings, runtime: Runtime | None = None) -> FastAPI:
    app = FastAPI(title="Project 06 Enterprise Agentic AI Platform", version="0.1.0", description="Read-only simulated enterprise agent platform with auditable human approval simulation.")
    # Defer persistent-store creation until an authenticated route is used.
    # Importing the ASGI app must not create files as a side effect.
    app.state.runtime = runtime

    def get_runtime(request: Request) -> Runtime:
        if request.app.state.runtime is None:
            request.app.state.runtime = Runtime(config)
        return request.app.state.runtime

    @app.get("/health")
    async def health(): return {"status":"healthy","service":"project06-agent-platform"}

    @app.get("/platform/status")
    async def platform_status(request: Request, principal: Principal = Depends(require("agent:read"))):
        rt=get_runtime(request)
        return {"status":"ready","agents":len(rt.agents.list()),"tools":len(rt.tools.list()),"llm_configured":bool(config.ollama_url),"enterprise_services":"simulated unless explicitly configured","user_id":principal.user_id}

    @app.get("/agents")
    async def list_agents(request: Request, principal: Principal = Depends(require("agent:read"))):
        return {"agents":[item.__dict__ for item in get_runtime(request).agents.list()]}

    @app.get("/tools")
    async def list_tools(request: Request, principal: Principal = Depends(require("agent:read"))):
        return {"tools":[item.__dict__ for item in get_runtime(request).tools.list()]}

    @app.post("/agent/investigations", response_model=Investigation)
    async def create_investigation(payload: InvestigationRequest, request: Request, principal: Principal = Depends(require("investigation:execute"))):
        try:
            result = await get_runtime(request).orchestration.investigate(payload, principal)
            return result
        except Exception as exc:
            emit("investigation.request_failed", error_type=type(exc).__name__)
            raise HTTPException(status_code=500, detail={"code":"investigation_failed","message":"Investigation could not be completed"}) from exc

    @app.get("/agent/investigations/{investigation_id}", response_model=Investigation)
    async def get_investigation(investigation_id: str, request: Request, principal: Principal = Depends(require("investigation:read"))):
        item=get_runtime(request).store.get_investigation(investigation_id,principal.user_id)
        if item is None: raise HTTPException(status_code=404, detail={"code":"investigation_not_found","message":"Investigation not found"})
        return item

    @app.post("/approvals", status_code=201)
    async def create_approval(payload: ApprovalRequest, request: Request, principal: Principal = Depends(require("investigation:execute"))):
        rt=get_runtime(request)
        if not rt.policy.approval_required(payload.action_type):
            raise HTTPException(status_code=422, detail={"code":"approval_not_required","message":"Unsupported or non-sensitive approval action"})
        return rt.approvals.request(payload,principal)

    @app.get("/approvals/{approval_id}")
    async def get_approval(approval_id: str, request: Request, principal: Principal = Depends(require("approval:read"))):
        item=get_runtime(request).store.get_approval(approval_id)
        if item is None: raise HTTPException(status_code=404,detail={"code":"approval_not_found","message":"Approval not found"})
        return item

    @app.post("/approvals/{approval_id}/decision")
    async def decide_approval(approval_id: str, payload: dict, request: Request, principal: Principal = Depends(require("approval:decide"))):
        if set(payload) != {"approve"} or not isinstance(payload["approve"], bool): raise HTTPException(status_code=422,detail={"code":"invalid_decision","message":"Body must contain boolean approve only"})
        try: return get_runtime(request).approvals.decide(approval_id,payload["approve"],principal)
        except KeyError as exc: raise HTTPException(status_code=404,detail={"code":"approval_not_found","message":"Approval not found"}) from exc
        except PermissionError as exc: raise HTTPException(status_code=403,detail={"code":"self_approval_denied","message":str(exc)}) from exc
        except ValueError as exc: raise HTTPException(status_code=409,detail={"code":"approval_state_conflict","message":str(exc)}) from exc

    app.add_middleware(CorrelationMiddleware)
    return app


class CorrelationMiddleware:
    """Pure ASGI middleware avoids a thread/loop bridge and propagates request IDs."""
    def __init__(self, app): self.app=app
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope,receive,send)
            return
        supplied = next((value.decode("latin1") for key,value in scope.get("headers",[]) if key.lower()==b"x-correlation-id"),None)
        cid=(supplied[:128] if supplied else new_correlation_id())
        token=correlation_id_var.set(cid)
        async def send_with_correlation(message):
            if message["type"]=="http.response.start":
                headers=list(message.get("headers",[]))
                headers.append((b"x-correlation-id",cid.encode("latin1","ignore")))
                message["headers"]=headers
            await send(message)
        try: await self.app(scope,receive,send_with_correlation)
        finally: correlation_id_var.reset(token)


app = create_app()
