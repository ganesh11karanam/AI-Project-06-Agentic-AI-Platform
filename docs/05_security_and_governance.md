# Security and Governance

## Trust boundaries

The user request, retrieved documents, model response and tool output are untrusted inputs. Authentication resolves the principal before execution. Deterministic RBAC and the tool policy authorize operations. The LLM can propose a plan, but cannot change policy, invent a user identity, approve an action, or authorize a tool.

## Local authentication

`PROJECT06_LOCAL_TOKENS` is JSON mapping opaque bearer tokens to `{user_id, roles}`. Tokens are read from the process environment. No token is stored in SQLite or logged. Example values in docs are placeholders for local learning only. Roles: `investigator`, `approver`, `viewer`, `admin`. Permissions are composed in `ROLE_PERMISSIONS`. Production should replace this adapter with an OIDC/OCI IAM verifier, validate issuer/audience/signature/expiry, and map groups to least-privilege permissions.

## Authorization matrix

| Action | Investigator | Approver | Viewer | Admin |
|---|---:|---:|---:|---:|
| View agents/tools | Yes | Yes | Yes | Yes |
| Execute investigation | Yes | No | No | Yes |
| Read own investigation | Yes | Yes (owner check still applies) | Yes (owner check still applies) | Yes (owner check still applies) |
| Propose sensitive action | Yes | No | No | Yes |
| Decide approval | No | Yes | No | Yes |
| Execute financial write | No | No | No | No |

## Financial-write control

No registered tool has write risk. `PolicyEngine` rejects write risk even if a principal has broad permission. Approval decision updates only the approval simulation record. No tool invokes invoice release, payment release, reconciliation posting or any other financial mutation. A future execution adapter must validate action type, payload, approver identity, pending approval ID/version, expiry, and one-time consumption at the business service boundary.

## Approval protections

- Requested identity comes from authenticated principal, never request payload.
- Decision identity comes from token principal; body contains only boolean `approve`.
- Requester cannot approve their own request.
- Only pending requests can transition.
- Optimistic version update blocks concurrent/replayed transitions.
- Decision event records actor and outcome.
- Approval is not equivalent to action execution.

## Data minimization and audit

Investigation facts and summaries are owner-scoped. Tool logs include identifiers, timing, retry count and failure type, not full confidential payloads or tokens. SQLite audit records actor, action, target, correlation ID, timestamp and minimal details. Production needs retention/deletion, encryption, access review, audit append-only guarantees, legal hold and SIEM export.

## Risks

1. Local opaque tokens are not signed/expiring enterprise tokens; use only in trusted local learning.
2. CORS, rate limiting, CSRF protection (if cookie auth is introduced), request size limits and API gateway controls are not configured.
3. SQLite file ACLs and backups need operating-system protection.
4. The planner accepts natural language and should receive prompt-injection testing and untrusted-document isolation before production.
5. MCP in-process demo has no remote transport auth; never expose it externally as-is.
6. Simulated sample records must never be interpreted as real customer/vendor information.

## Governance rules

Use least privilege; preserve source labels and confidence; fail closed for unauthorized tools; bound iterations, timeouts and retry attempts; retry reads only; preserve partial results; require a human for sensitive financial operations; separate knowledge-policy evidence from transaction evidence; and audit the result with correlation IDs.
