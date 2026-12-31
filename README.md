# Project 06 — Enterprise Agentic AI Platform

Reusable, read-only enterprise investigation platform for the AI learning programme. Built for Python 3.10 and the existing `enterprise-rag` environment. All demo records are explicitly simulated. No Oracle Fusion or OCI services are contacted.

## Quick start

Use the existing environment, set a local opaque token, and start the API in the foreground:

```powershell
conda activate enterprise-rag
$env:PROJECT06_LOCAL_TOKENS='{"dev-investigator-token":{"user_id":"ganesh.karanam","roles":["investigator"]},"dev-approver-token":{"user_id":"finance.approver","roles":["approver"]}}'
python -m uvicorn main:app --host 127.0.0.1 --port 8060
```

Stop with Ctrl+C. Swagger is at `http://127.0.0.1:8060/docs`. Tokens above are examples to replace locally; never commit real tokens. See [operations](docs/06_operational_deployment_guide.md).

## Validate

```powershell
./scripts/run_tests.ps1
python -B -c "import ast,pathlib; [ast.parse(p.read_text(encoding='utf-8')) for p in pathlib.Path('.').rglob('*.py')]; print('syntax ok')"
```

Run these commands in a normal local PowerShell session with loopback access. The agent execution sandbox blocks localhost socket connections, while the same probes pass in the host session. `run_tests.ps1` selects a Windows Selector event loop for pytest only and uses a unique temp directory. Application runtime policy is unchanged. The deterministic suite does not require Ollama. Optional live checks are `python -B scripts/validate_live_ollama.py`, `python -B scripts/validate_http_scenarios.py`, and `python -B scripts/validate_process_restart.py`.

## Platform scope

- Six registered agents: supervisor, customer, invoice, payment, supplier investigation, and enterprise IT operations.
- Owner-scoped SQLite investigation history and working memory.
- Read-only simulated finance, supplier, and IT tools.
- Official MCP Python SDK server with tested local tool/resource discovery, invocation, and invalid request handling.
- Project 04 RAG service interface and adapter; no unsafe import coupling.
- Human approval simulation with requester separation, optimistic version check, and replay blocking. Approval does not execute the underlying financial action.
- Oracle Fusion read adapter boundary and OCI deployment mapping, with no live credentials or external service claim.

Full implementation and learning documentation is under `docs/`.

## Business problem and learning goals

The platform demonstrates how enterprise investigation workflows can use coordinated agents while retaining read-only data access, owner-scoped memory, explicit approval simulation, and observable execution. Learning areas include agent orchestration, MCP, REST adapters, retrieval boundaries, security, persistence, and operational validation.

## Architecture and technologies

A FastAPI service composes a supervisor, specialist agents, local tools, SQLite persistence, an MCP server/client boundary, and adapters for RAG and enterprise services. The current implementation uses Python, FastAPI, SQLite, Ollama where enabled, and the official MCP Python SDK. See [architecture and design](docs/02_architecture_and_design.md) and [subsystem diagrams](docs/diagrams/subsystems.md).

## Installation

Use Python 3.10 and the existing environment described above, or create a virtual environment and install `requirements.txt`. Copy `.env.example` to `.env` only when local overrides are needed. Keep real tokens and service credentials out of Git.

## Simulation, limitations, and future work

Finance, supplier, and IT records are simulated; no Oracle Fusion or OCI services are contacted. The approval flow models human approval but does not execute the underlying business action. Future work includes a separately secured live-system adapter, deployment hardening, and additional operational monitoring. The test suite and optional live checks are described in the execution guide; no new test results are claimed here.
