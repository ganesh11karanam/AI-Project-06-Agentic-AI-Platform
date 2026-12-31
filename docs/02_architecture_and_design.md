# Architecture and Design

## Overall architecture

```mermaid
flowchart LR
  U[User / Swagger] --> API[FastAPI Experience + Correlation]
  API --> SEC[Local Auth + RBAC]
  SEC --> ORCH[Bounded Orchestrator]
  ORCH --> PLAN[Planning Engine]
  PLAN -->|optional| OLLAMA[Ollama Qwen]
  PLAN -->|fallback| DET[Deterministic Planner]
  ORCH --> REG[Agent Registry]
  REG --> SUP[Supervisor]
  REG --> FIN[Customer / Invoice / Payment]
  REG --> EXT[Supplier / IT Ops]
  FIN --> TR[Tool Registry + Policy]
  EXT --> TR
  TR --> SIM[Simulated Services]
  TR --> REST[Read-only REST Adapter]
  TR -.protocol boundary.-> MCP[MCP SDK Server]
  ORCH --> MEM[Memory Interface]
  MEM --> DB[(SQLite)]
  ORCH --> RAG[Project 04 RAG Interface]
  ORCH --> AUD[Audit + Structured Logs]
  API --> HITL[Approval Simulation]
  HITL --> DB
  FUS[Future Oracle Fusion Adapter] -.read interface.-> REST
```

## Supervisor and specialist sequence

```mermaid
sequenceDiagram
  actor User
  participant API
  participant Planner
  participant Registry
  participant Orchestrator
  participant Agent
  participant Tool
  participant Store
  User->>API: POST investigation + bearer token
  API->>API: authenticate, authorize, correlation ID
  API->>Planner: objective + execution limits
  Planner-->>API: validated plan (LLM or fallback)
  API->>Orchestrator: plan + principal
  loop ordered tasks up to max_iterations
    Orchestrator->>Registry: resolve agent_id
    Registry-->>Orchestrator: agent registration
    Orchestrator->>Agent: execute task/context
    Agent->>Tool: invoke allowlisted read tool
    Tool->>Tool: deterministic policy and timeout
    Tool-->>Agent: result + source
    Agent-->>Orchestrator: structured AgentResult
  end
  Orchestrator->>Store: history, memory, audit
  Orchestrator-->>API: consolidated evidence and partial status
  API-->>User: response + X-Correlation-ID
```

## Separation of concerns

Supervisor selects/co-ordinates and summarizes. Specialists extract IDs and interpret service fields. Deterministic services own financial truth. Tools enforce authorization and read/write risk. Pydantic schemas validate plans and wire contracts. SQLite stores metadata and memory. Approval records are not execution credentials. Adapters isolate external service protocols.

## Agent registry lifecycle

Registrations carry ID, name, description, domain, capabilities, required permission, tool IDs, version, status and execution bounds. `AgentRegistry.register`, `list`, `get`, and `by_capability` are framework independent. Supervisor refers to IDs from plans and resolves through the registry; adding an agent does not require a supervisor code path. Initial registrations are composed in `Runtime`.

## Tool registry and permission flow

Each `ToolSpec` declares category, required permissions, timeout, bounded retry count, idempotency and risk. `ToolRegistry.invoke` checks registration and deterministic policy before calling a handler. Retries are limited to declared idempotent operations. No write-risk tools are exposed. Direct Python calls use registry invocation; REST uses `EnterpriseRESTClient` GET; MCP uses official `ClientSession` discovery and `call_tool`.

## Planning flow

The optional Ollama planner asks for JSON, limits task count, validates with `InvestigationPlan`, and enforces the allowed agent-ID set. Any connection, JSON, validation or allowlist failure selects deterministic fallback. Agent/tool RBAC is checked again at execution, so an LLM plan cannot grant permissions. The deterministic fallback routes keywords/IDs to existing specialist capabilities.

## Memory architecture

```mermaid
flowchart TB
  REQUEST[Current request] --> STM[Short-term conversation memory]
  REQUEST --> WM[Working investigation context]
  AGENT[Agent results / dependencies] --> WM
  WM --> MS[MemoryService interface]
  MS --> SQL[(SQLite persistent metadata)]
  SQL --> OWN[Owner + investigation scoped queries]
  SQL --> RET[Retention policy required before production]
```

Short-term memory is process-local and keyed by conversation. Working context is represented by the current plan and result collection. Persistent memory stores result summaries and investigation history by owner/investigation. Credentials and token values are never written. Retention deletion and encryption at rest remain production tasks.

## RAG integration

```mermaid
flowchart LR
  Agent --> IFACE[RAGService protocol]
  IFACE --> P04[Injected Project 04 callable]
  IFACE --> DEMO[DemoRAGAdapter]
  P04 --> OUT[Answer, source references, retrieval state, confidence]
  DEMO --> OUT
  OUT -.knowledge evidence.-> Agent
  TX[Live finance adapter] -.transaction facts.-> Agent
```

Policy documents are knowledge evidence and never transaction proof. Direct import is avoided because Project 04 uses a conflicting Python `app` namespace; inject a stable callable or later provide a dedicated service boundary.

## Human approval lifecycle

```mermaid
stateDiagram-v2
  [*] --> Pending: propose sensitive action
  Pending --> Approved: authorized distinct approver
  Pending --> Rejected: authorized approver
  Pending --> Expired: expiration policy (future scheduled job)
  Pending --> Cancelled: authorized cancellation (future endpoint)
  Approved --> Executed: future execution adapter only
  Approved --> [*]: current simulation ends here
```

Current phase implements pending/approved/rejected and replay prevention. Expiry, cancellation and execution are intentionally not implemented as fake action; execution is not connected.

## Security and governance

```mermaid
flowchart LR
  TOKEN[Bearer token] --> AUTH[Local authentication adapter]
  AUTH --> PRINCIPAL[Resolved principal + roles]
  PRINCIPAL --> RBAC[RBAC permission check]
  RBAC --> POLICY[Deterministic tool/risk policy]
  POLICY -->|read| TOOL[Read tool]
  POLICY -->|write| DENY[Denied in this platform]
  RBAC --> HITL[Approval decision endpoint]
  HITL --> DISTINCT[Different authorized approver]
  DISTINCT --> VERSION[Pending state + CAS version]
```

## Observability and fault tolerance

```mermaid
flowchart LR
  R[Request] --> CID[Correlation ID middleware]
  CID --> LOG[Structured JSON events]
  CID --> INV[Investigation ID]
  INV --> TASK[Task and agent timing]
  TASK --> TOOL[Tool duration and retry count]
  TOOL --> RESULT[Preserved partial results]
  PLAN[Ollama failure] --> FALLBACK[Deterministic fallback]
  TOOLERR[Tool timeout/error] --> ISOLATE[Agent failure isolation]
  ISOLATE --> RESULT
```

## Enterprise integration and deployment

Oracle adapter receives a token provider and exposes read methods. Production should use short-lived OAuth client credentials from a secrets service and narrow resource scopes; no credentials are included here. OCI mapping: IAM/identity domains for principals, API Gateway for ingress, Generative AI for managed model access, Object Storage for documents, Autonomous Database for durable state, and Logging/Monitoring for telemetry.

```mermaid
flowchart TB
  CLIENT[Browser / enterprise client] --> GW[OCI API Gateway + WAF]
  GW --> APP[Containerized FastAPI replicas]
  APP --> ID[OCI IAM / identity domain]
  APP --> LLM[OCI Generative AI or private Ollama]
  APP --> DB[(Autonomous DB; SQLite only for local learning)]
  APP --> OBJ[Object Storage / Project 04 knowledge]
  APP --> FUS[Oracle Fusion REST via adapter]
  APP --> OBS[OCI Logging + Monitoring + tracing]
  APPROVER[Human approver] --> GW
```

Containerization is local packaging only. No cloud resources were created. See [deployment guide](06_operational_deployment_guide.md).
