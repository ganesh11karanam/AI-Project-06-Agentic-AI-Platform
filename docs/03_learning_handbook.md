# Project 06 Learning Handbook

## Learning goals

Build a platform whose orchestration is reusable while business capabilities are registered as agents and tools. Learn the difference between a model proposal and an authorized action; typed contracts vs prompts; REST vs MCP invocation; memory vs audit; knowledge retrieval vs transaction evidence; and a local simulation vs a production integration.

## Vocabulary

- **Agent:** capability implementation that accepts a task and returns a typed result.
- **Supervisor:** coordinator that plans/dispatches and consolidates; it does not own specialist calculations.
- **Tool:** explicitly registered operation with a schema, risk, permissions and execution bounds.
- **Investigation context:** shared IDs, objective, plan, task results, evidence, errors, timing and status.
- **MCP:** standard protocol for exposing tools/resources to model or client applications. The project uses the official SDK; it does not hand-roll protocol messages.
- **RAG:** retrieved knowledge with source references; it is not proof of a particular transaction state.
- **HITL:** human decision on a proposed sensitive action. Here it records approval only and does not execute it.
- **Idempotent read:** repeating the operation has no side effect; bounded retries are allowed only for declared idempotent tools.
- **RBAC:** deterministic role-to-permission mapping checked independently of model output.

## Component walkthrough by milestone

| Milestone | Learning concepts and implementation | Test/evidence | Limitation / outcome |
|---|---|---|---|
| 1 Foundation | Module boundaries; composition root; Python 3.10 and package pinning | imports, syntax pass | One local app; SQLite metadata |
| 2 Security/API | Bearer auth, resolved principal, RBAC, correlation middleware, OpenAPI | 401/403/owner-scope HTTP tests | Local token map only |
| 3 Contracts/registry | Pydantic results/plans/errors; dynamic metadata lookup | registry and invalid-plan tests | Initial examples registered in Runtime |
| 4 Supervisor | Ordered specialist dispatch and evidence-first consolidation | five scenario and partial error design tests | Sequential only; no autonomous write |
| 5 Planning | Ollama JSON response validation and deterministic fallback | deterministic schema tests | Live Qwen call is optional and not a unit-test dependency |
| 6 Tool framework | ToolSpec, registry, policy, risk, timeout/retry metadata | no-write and policy-denial tests | Fixture handlers for demo scenarios |
| 7 MCP | FastMCP server/tool/resource and ClientSession list/call using the official SDK | local tool discovery/invocation, invalid tool/arguments and resource tests passed | Remote transport auth is not configured |
| 8 Memory | Storage protocol, short-term map, owner-scoped SQLite | persistence and isolation tests | Retention/encryption production work |
| 9 RAG | Protocol + Project04 adapter + demo knowledge result | source-kind separation test | Project04 import/service not wired |
| 10 Approval/governance | Separate requester/approver, pending-only CAS decision | auth, self-approval, replay tests | Approval has no execution adapter |
| 11 Observability/faults | JSON events, correlation, bounded plan/tool attempts, partial status | correlation and partial preservation tests | OpenTelemetry exporter not installed/configured |
| 12 Enterprise adapters | Read-only REST client and Oracle Fusion protocol boundary | mocked REST and adapter-contract tests | No Fusion endpoint/credential used |
| 13 Scenarios | Invoice, customer/payment, supplier, IT, approval proposal | local HTTP suite | All enterprise rows are labeled simulated |
| 14 Deployment | local foreground run, Dockerfile/Compose, OCI map, runbooks | container config review and local suite | No image build or OCI deployment claim |

## Data flow exercise

Use `/docs` to submit a natural-language investigation. Observe `reasoning_source`, task IDs, agent IDs, source labels, `simulation` markers, findings, errors and correlation ID. Compare `POST /approvals` and decision endpoint. An approved status is a record; it is not an executed payment. Try a viewer token on execution and see the 403 result.

## Suggested extension exercises

1. Add a supplier compliance agent through `AgentRegistration` and a `ToolSpec`; leave supervisor generic.
2. Inject a fake `RAGService` and show a policy citation separately from invoice transaction data.
3. Add a mock REST transport test, then configure a dedicated Project 05 service URL and scoped token for read-only integration.
4. Add explicit approval expiry/cancel transitions plus tests before adding an execution adapter.
5. Swap SQLite behind `MemoryStorage` for a production persistence implementation without editing agent contracts.
6. Add OpenTelemetry only after choosing an exporter and reviewing data minimization.

## Problems and resolutions

- **Python version:** current Python is 3.10.22. Official MCP SDK v2 needs Python 3.11+, so SDK 1.30.0 is used.
- **Project 04 namespace overlap:** direct importing its `app` package can select the wrong module. A protocol + injected callable is safer.
- **Event loop:** restricted sandbox loopback denial blocked socketpair initialization. Host-session default and Selector probes pass. Selector policy is configured only in pytest, never in app runtime.
- **Filesystem bytecode permissions:** compileall could not write `__pycache__`; syntax validation uses `ast.parse` and `python -B` avoids bytecode writes.

## Outcomes

Students should be able to trace an investigation from API authentication through plan validation and tool policy to stored evidence, explain why LLM output is untrusted, and distinguish a demo from live enterprise connectivity.
