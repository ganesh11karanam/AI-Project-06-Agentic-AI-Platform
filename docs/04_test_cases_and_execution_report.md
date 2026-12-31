# Test Cases and Execution Report

## Test design

## Inspected runtime

| Component | Observed version/status |
|---|---|
| Python | 3.10.22, `enterprise-rag` Conda environment |
| FastAPI | 0.162.5 |
| Starlette | 1.7.0 |
| Uvicorn | 0.54.0 |
| AnyIO | 4.16.0 |
| HTTPX | 0.29.0 |
| pytest | 9.2.0 |
| MCP Python SDK | 1.30.0 |
| Ollama | local endpoint reachable; `qwen2.5:0.5b` listed |
| WSL2 / Docker | WSL not installed; Docker CLI unavailable |

No package was installed during this validation turn. The MCP SDK and its compatible transitive packages were already present from the earlier Project 06 implementation step; `pip check` passed.

The tests use FastAPI TestClient and temporary SQLite files. No running server, Ollama, Fusion, OCI, credentials, or package installation is required for deterministic tests.

| Area | Scenario | Expected behavior |
|---|---|---|
| HTTP/API | health, status, registry, tools, correlation response header | actual TestClient requests and verified bodies/statuses |
| Authentication | absent/invalid bearer | 401 |
| Authorization | viewer starts investigation/proposes action | 403 |
| Registry | six agent IDs and capability plan | registry resolves registered specialists |
| Planning | known invoice objective | validated deterministic tasks; malformed Pydantic shape rejected |
| Orchestration | invoice/supplier tasks | both results and source markers retained |
| Customer/payment | C1001 question | customer and payment agents selected |
| Supplier | S1001 compliance question | missing document and blocker returned |
| IT Ops | integration failure question | simulated degraded status and recommendation returned |
| Persistence | owner loads investigation | owner 200; different principal sees 404 |
| Approval | request, self-approve, distinct approve, replay | 201; 403; 200; 409 |
| Write boundary | tool registry metadata and policy | read-only tools; write-risk invocation denied |
| MCP | official SDK session, tool/resource discovery and reads | tool response, schema rejection, unknown tool error and resource content verified |
| RAG | adapter source type | knowledge source explicitly separated from transaction evidence |

## Commands

```powershell
conda activate enterprise-rag
./scripts/run_tests.ps1
python -B -c "import ast,pathlib; [ast.parse(p.read_text(encoding='utf-8')) for p in pathlib.Path('.').rglob('*.py')]; print('syntax ok')"
```

## Results

Final command: `python -B -m pytest -q -p no:cacheprovider -p no:huggingface_hub --basetemp <unique writable temp directory>` with `PROJECT06_TEST_EVENT_LOOP=selector`. Result: **31 passed, 0 failed, 0 skipped**, plus one upstream FastAPI/OpenTelemetry deprecation warning. Coverage: 14 platform/contract tests, 4 REST adapter tests, 8 HTTP TestClient tests, and 5 MCP SDK integration tests. Source syntax parsing passed for 28 Python files. The run used the host session because the execution sandbox blocks localhost socket connections.

## Runtime evidence

- Default Proactor and Windows Selector policies each completed `asyncio.run(asyncio.sleep(0))` and a task probe in separate child Python processes when run with host loopback access. A local TCP connection and synchronous HTTPX request to an ephemeral local test server also passed.
- FastAPI TestClient returned health 200. A bounded Uvicorn child served `/health` with 200 and `/agents` without a bearer with 401, then exited. The two-process persistence script later started/stopped Uvicorn with exit code 0 both times.
- Five in-process HTTP scenarios completed: supplier invoice (200, invoice + supplier), customer overdue/payment (200, customer + payment), supplier compliance (200, supplier), IT integration (200, IT operations), and approval simulation (proposal 201, decision 200). All enterprise facts were marked simulated. No financial write was executed.
- MCP SDK integration: discovered `get_invoice` and its schema, invoked it successfully for `INV10025`, read the simulated AP policy resource, and verified an unknown tool plus invalid arguments return MCP errors. This is a local in-process MCP transport; remote MCP authentication was not configured.
- Real process persistence: one Uvicorn process created an investigation (200); after graceful shutdown and a second Uvicorn process start against the same temporary SQLite file, retrieval returned 200 for the same investigation ID. Owner identity and audit/correlation data were also verified in HTTP tests.
- Ollama `/api/tags` returned 200 and listed `qwen2.5:0.5b`. Live Qwen planning returned a Pydantic-valid plan; deterministic capability coverage added the supplier task the model initially omitted. Mocked malformed-response and timeout tests select deterministic fallback.
- Live plan safety normalized Qwen's returned capability name, removed an unrelated payment task, and retained invoice/supplier tasks with the original objective. The source is recorded as `ollama:qwen2.5:0.5b+deterministic_scope` (suffix can vary with model output).
- Separate Project 05 backend: its documented `127.0.0.1:8001` health and OpenAPI endpoints returned 200 through Project 06’s REST client/HTTPX. Unauthenticated customer and invoice GETs returned 401. No service token was used, so successful protected finance-record retrieval and direct agent-to-backend data use remain unverified. Ports 8000/8002 were unavailable at validation time.
- WSL2 is not installed; Docker is not available on PATH, so neither fallback testing nor image build was run.

## Async root cause

The initial hang occurred only inside the restricted execution sandbox. There, `socket.socketpair()` blocks in Python’s Windows TCP fallback because localhost connection attempts are denied (`WinError 10013`). Under the host session with explicitly approved local-loopback diagnostics, the same default and Selector loop probes succeeded. This is sandbox network isolation, not a broken system Python or application loop. No Python standard-library or machine-wide policy was changed. Pytest selects Selector policy only in its own process through `tests/conftest.py`.

## Coverage gaps to close for production

- Successful authenticated Project 05 customer/invoice record retrieval (requires a suitable read-only service token).
- Separate Project 05 backend adapter use by the specialists; current scenario agents intentionally use marked simulated records.
- Remote MCP transport authentication and authorization.
- Docker image build and OCI deployment acceptance tests.
- WSL2 validation because WSL is not installed.
- SQLite concurrent approval decisions under multiple processes and crash recovery.
- Privacy/retention deletion, audit tamper resistance, encryption at rest and rate limiting.
- A real Project 04 endpoint contract and a test of source/citation fidelity.
- Docker image build and health probe; OCI deployment acceptance tests.
