# Major Subsystem Diagrams

These diagrams complement the system overview in [architecture and design](../02_architecture_and_design.md). They describe the implemented boundaries and mark future services as future.

## 1. Overall enterprise platform

```mermaid
flowchart LR
  User --> FastAPI --> Auth --> Orchestrator
  Orchestrator --> Planner
  Planner --> Ollama
  Planner --> Fallback
  Orchestrator --> AgentRegistry --> Specialists
  Specialists --> ToolRegistry --> Policy --> ReadAdapters
  Orchestrator --> SQLite
  Orchestrator --> RAGInterface
```

## 2. Agent lifecycle

```mermaid
stateDiagram-v2
  [*] --> Registered
  Registered --> Available
  Available --> Running: task assigned
  Running --> Completed
  Running --> Failed
  Running --> Blocked: policy denies
  Failed --> Available: next independent task
  Completed --> [*]
```

## 3. Supervisor and specialists

```mermaid
sequenceDiagram
  Supervisor->>Planner: objective + bounds
  Planner-->>Supervisor: validated tasks
  loop each ordered task
    Supervisor->>Registry: resolve agent ID
    Registry-->>Supervisor: specialist contract
    Supervisor->>Specialist: execute task
    Specialist->>Tool: allowlisted read
    Tool-->>Specialist: data + source
    Specialist-->>Supervisor: AgentResult
  end
  Supervisor->>Supervisor: consolidate findings, no calculations
```

## 4. Planning and reasoning

```mermaid
flowchart TD
  Objective --> TryOllama
  TryOllama --> ParseJSON --> PydanticValidate --> AgentAllowlist
  TryOllama -.unavailable or invalid.-> DeterministicPlanner
  AgentAllowlist -.invalid.-> DeterministicPlanner
  AgentAllowlist --> BoundedPlan
  DeterministicPlanner --> BoundedPlan
  BoundedPlan --> AuthorizationAtExecution
```

## 5. Agent registry

```mermaid
flowchart LR
  Registration[ID, capabilities, schema, permissions, tools, limits] --> Registry
  Registry --> Lookup[Lookup by ID]
  Registry --> Discovery[List registrations]
  Registry --> Match[Capability selection]
  Match --> Supervisor
```

## 6. Tool registry

```mermaid
flowchart LR
  Agent --> Invoke
  Invoke --> LookupTool
  LookupTool --> PermissionCheck
  PermissionCheck --> RiskCheck
  RiskCheck -->|read| TimeoutRetry
  RiskCheck -->|write| Deny
  TimeoutRetry --> Handler
```

## 7. MCP client and server

```mermaid
sequenceDiagram
  participant C as Official SDK ClientSession
  participant S as FastMCP server
  C->>S: initialize
  C->>S: list_tools
  S-->>C: get_invoice schema
  C->>S: call_tool get_invoice
  S-->>C: simulated invoice result
  C->>S: list_resources/read_resource
  S-->>C: demo policy knowledge resource
```

## 8. Memory architecture

```mermaid
flowchart TB
  Conversation --> ShortTerm[Process-local conversation memory]
  Tasks --> Working[Current context + results]
  Working --> Interface[MemoryStorage / MemoryService]
  Interface --> SQLite[Owner-scoped persistent memory]
  SQLite --> History[Investigation history]
```

## 9. RAG integration

```mermaid
flowchart LR
  Agent --> Protocol[RAGService protocol]
  Protocol --> Project04[Injected Project 04 callable]
  Protocol --> TestAdapter[Demo adapter]
  Project04 --> Knowledge[Knowledge source + citation]
  TestAdapter --> Knowledge
  FinanceAdapter --> Facts[Live transaction facts]
  Knowledge -.never overrides.-> Facts
```

## 10. Human approval workflow

```mermaid
sequenceDiagram
  Investigator->>ApprovalAPI: propose action
  ApprovalAPI->>Policy: require sensitive action type
  ApprovalAPI->>SQLite: pending + requester identity
  Approver->>ApprovalAPI: approve/reject
  ApprovalAPI->>RBAC: approval:decide
  ApprovalAPI->>State: requester differs, pending, CAS version
  State-->>Approver: approved/rejected record
  Note over State: no business action is executed
```

## 11. Security and governance

```mermaid
flowchart LR
  Bearer --> Auth --> Principal --> RBAC
  RBAC --> Investigation
  RBAC --> ToolPolicy
  ToolPolicy -->|read and permitted| Tool
  ToolPolicy -->|write| Deny
  RBAC --> ApprovalDecision --> DistinctApprover --> ReplayCheck
```

## 12. Observability

```mermaid
flowchart LR
  Request --> CorrelationID
  CorrelationID --> InvestigationID --> TaskID --> AgentID --> ToolID
  ToolID --> Duration[Duration + retries]
  Duration --> StructuredLog
  TaskResult --> Audit[Actor + action + target]
```

## 13. Fault-tolerant execution

```mermaid
flowchart TD
  Start --> BudgetCheck
  BudgetCheck --> AgentExecution
  AgentExecution --> ToolTimeout
  ToolTimeout --> Retry{Declared idempotent and retries left?}
  Retry -->|yes| ToolTimeout
  Retry -->|no| FailureResult
  FailureResult --> PreservePriorFindings
  LLMFailure --> DeterministicFallback --> BudgetCheck
```

## 14. Enterprise integration

```mermaid
flowchart LR
  FinanceAgent --> FinanceReadAdapter
  FinanceReadAdapter --> Project05REST[Future Project 05 REST endpoint]
  FinanceReadAdapter --> OracleAdapter[Oracle Fusion REST adapter]
  SupplierAgent --> SupplierREST[Future supplier service]
  ITAgent --> ITSM[Future ITSM/monitoring adapter]
  OCIAdapter[OCI services] -.identity, model, data, telemetry.-> Platform
  DemoFixtures -.current tested mode.-> Agents
```

## 15. Deployment architecture

```mermaid
flowchart TB
  User --> Gateway[Future OCI API Gateway]
  Gateway --> API[Project 06 container]
  API --> IdP[Future OCI IAM]
  API --> Model[Ollama or OCI Generative AI]
  API --> Store[SQLite local; Autonomous DB future]
  API --> RAG[Project 04 adapter/service]
  API --> Fusion[Oracle Fusion read adapter]
  API --> Telemetry[Future OCI Logging / Monitoring]
```

## 16. Complete business investigation sequence

```mermaid
sequenceDiagram
  actor User
  participant API
  participant Identity
  participant Planner
  participant Supervisor
  participant Invoice
  participant Supplier
  participant Tools
  participant DB
  User->>API: invoice investigation
  API->>Identity: resolve token and permissions
  Identity-->>API: principal
  API->>Planner: objective
  Planner-->>Supervisor: ordered invoice + supplier plan
  Supervisor->>Invoice: inspect INV10025
  Invoice->>Tools: read invoice
  Tools-->>Invoice: simulated hold record
  Supervisor->>Supplier: inspect compliance
  Supplier->>Tools: read supplier profile
  Tools-->>Supplier: missing document
  Invoice-->>Supervisor: findings + source
  Supplier-->>Supervisor: findings + source
  Supervisor->>DB: persist owner-scoped investigation + audit
  Supervisor-->>API: evidence-based recommendation
  API-->>User: findings + simulation label + correlation ID
```
