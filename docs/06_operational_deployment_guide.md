# Operational and Deployment Guide

## Local prerequisites

- Windows with Anaconda already installed.
- Existing `enterprise-rag` Conda environment and Python 3.10.22.
- Project dependencies represented in `requirements.txt`; MCP SDK 1.30.0 is the only intentionally added top-level dependency.
- Ollama is optional for deterministic fallback and tests.

## Start locally

Run in a foreground PowerShell terminal; no background service is required:

```powershell
cd C:\AI-Learning\Project-06-Enterprise-Agentic-AI-Platform
conda activate enterprise-rag
$env:PROJECT06_LOCAL_TOKENS='{"dev-investigator-token":{"user_id":"ganesh.karanam","roles":["investigator"]},"dev-approver-token":{"user_id":"finance.approver","roles":["approver"]}}'
python -m uvicorn main:app --host 127.0.0.1 --port 8060
```

Keep the environment variable local and replace placeholder token values. Stop with Ctrl+C. SQLite defaults to `%LOCALAPPDATA%\Project06\project06.db`; set `PROJECT06_DATABASE_PATH` to a protected writable location if required. The project was started in a bounded Uvicorn child and shut down cleanly in the process-restart validation. The restricted coding sandbox blocks localhost sockets; run from a normal host terminal for local HTTP access.

## Verify with HTTP

Open `http://127.0.0.1:8060/docs`, use the bearer token, then call:

```powershell
$headers=@{ Authorization='Bearer dev-investigator-token' }
Invoke-RestMethod -Uri http://127.0.0.1:8060/health
Invoke-RestMethod -Uri http://127.0.0.1:8060/agents -Headers $headers
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8060/agent/investigations -Headers $headers -ContentType 'application/json' -Body '{"objective":"Investigate invoice INV10025 and identify the hold"}'
```

Use the approver token with `POST /approvals/{id}/decision`. An approved request remains simulated and no financial service is called.

## Optional Ollama planning

```powershell
$env:PROJECT06_OLLAMA_URL='http://127.0.0.1:11434'
$env:PROJECT06_OLLAMA_MODEL='qwen2.5:0.5b'
```

No Ollama service is started by this project. `python -B scripts/validate_live_ollama.py` checks model availability and structured planning with HTTP timeouts. If the request fails or returned content violates the plan schema/agent allowlist, deterministic fallback handles supported cases. In the validation run, Qwen returned a valid invoice task and deterministic coverage added a supplier task.

## Docker packaging

The Dockerfile uses a slim Python 3.10 base and installs pinned requirements. Build/run commands are documented but image build is not asserted. Supply secrets through the deployment secret manager rather than an image layer or checked-in compose environment. Persistent SQLite requires a mounted protected volume. For multiple replicas, replace SQLite with a shared production database before scaling.

## OCI target mapping

- OCI API Gateway/WAF: ingress, request controls and external auth boundary.
- OCI IAM/identity domains: user/service identity.
- OCI Generative AI: managed model endpoint, if approved.
- Object Storage: enterprise knowledge sources and ingestion lifecycle.
- Autonomous Database: multi-replica investigation/audit state.
- OCI Logging/Monitoring: structured logs, metrics and trace export.
- Private network path and scoped OAuth: Oracle Fusion REST.

No cloud resources have been created and no OCI deployment has occurred.

## Operations checklist

- Configure token issuer/auth adapter and secret rotation.
- Configure least-privilege Oracle service account and endpoint allowlist.
- Set execution, body, concurrency and rate limits.
- Protect DB files, backups and logs; define retention and deletion.
- Add readiness probes for DB and required adapters without making liveness dependent on LLM.
- Export OpenTelemetry with redaction and sampling.
- Monitor fallback frequency, tool errors, latency, partial results and approval age.
- Validate migrations and backup recovery before production.
