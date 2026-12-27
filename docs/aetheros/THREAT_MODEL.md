# AetherOS threat model

Scope: the AetherOS API, MCP/A2A endpoints, agents, and the Next.js BFF.
Method: STRIDE per trust boundary. Each row says what we do today and what
is still open.

## Trust boundaries

1. Browser ↔ Next.js BFF
2. BFF / API-key clients / external agents ↔ FastAPI
3. Untrusted content (customer messages, knowledge docs, lead forms, partner agent output) ↔ agents
4. Agents ↔ tools with side effects
5. Tenant ↔ tenant (shared database)

## Threats and mitigations

| # | Threat | Mitigation | Tests |
|---|--------|------------|-------|
| T1 | **Prompt injection** in tickets, leads, knowledge or goals makes an agent take an action | Weighted injection detector (English + Roman Urdu) on inputs; flagged knowledge never embedded/retrieved; agents can only *propose* tools in their allow-list; every side effect passes the policy engine, which also scans arguments; risky tools need a human | `test_knowledge_search_and_injection_quarantine`, `test_goal_injection_rejected`, security eval suite (22 cases, recall 1.0, FPR 0.0) |
| T2 | **Approval tampering**: arguments edited after approval (e.g. refund 1,000 → 90,000) | Approval bound to sha256 of canonical arguments + HMAC signature; mismatch → `invalidated`; single use; TTL | `test_approval_invalidated_when_arguments_change`, `test_approval_single_use` |
| T3 | **Cross-tenant access** | Every repository query filtered by `workspace_id`; IDs from other tenants return 404; `X-Workspace-ID` mismatch → 403 in middleware and dependency | `test_products_are_tenant_isolated`, `test_cross_tenant_header_blocked`, `test_workspace_creation_and_isolation` |
| T4 | **Privilege escalation** inside a workspace | Role ranks owner > admin > member; approvals, audit, keys, agent config require admin; HIGH/CRITICAL approvals require owner/admin; only owner adds admins / changes roles | `test_members_management` |
| T5 | **Over-privileged agents** | Per-agent tool permission matrix; untrusted/API-key principals sandboxed by policy; scopes on API keys | `test_agent_least_privilege_via_mcp`, `test_api_key_scopes_and_revocation` |
| T6 | **Session theft** | Tokens only in httpOnly, SameSite=Lax cookies (never readable by JS); 30-min access tokens; refresh rotation with family revocation on reuse | `test_refresh_token_rotation_and_reuse_detection` + live BFF check |
| T7 | **Credential stuffing / brute force** | Per-IP **and** per-email sliding window (10/min) on login; global per-IP limiter | `test_login_rate_limit` |
| T8 | **PII leakage** via logs, audit, memory | Logging filter redacts emails, phones, CNIC, cards (Luhn), IBAN, bearer tokens, API keys; audit payloads redacted; PII memory requires explicit consent and is Fernet-encrypted | `test_pii_redacted_in_logs`, `test_memory_policies` |
| T9 | **Duplicate side effects** (retries, double clicks, resumed workflows) | Idempotency key per (run, agent, tool, args); `tool_calls` ledger; email adapter dedupes on key | `test_idempotent_tool_call` |
| T10 | **Malicious or impersonated A2A agent** | Card validation (schema, auth scheme required, HTTPS outside localhost, host must match registered URL); partner keys encrypted at rest; partner output treated as untrusted text and quality-checked; circuit breaker + local fallback | `test_rejects_malformed_card`, `test_external_agent_round_trip_and_fallback` |
| T11 | **Audit log tampering** | Per-workspace hash chain; verify endpoint reports the first broken sequence | `test_sell_products_end_to_end_with_approvals` (chain verify) |
| T12 | **Open proxy / SSRF via BFF** | BFF forwards only `api/*` and `mcp/*` paths to one configured origin; rejects `..` | live check (`/api/aos/health` → 404) |
| T13 | **Resource abuse** | 2 MB body limit; pagination caps; agent timeouts; workflow step counter | — |
| T14 | **Unsafe marketing claims** | Forbidden-claims policy (e.g. "guaranteed results") denies send/publish; quality agent checks drafts | policy eval suite |

## Residual risks and next steps

- The heuristic engine is robust to injection because it does not follow
  instructions; with `AGENT_ENGINE=llm`, add output-side constraint checks
  and red-team evals before enabling auto-send.
- The login throttle and A2A task store are in-memory per process; move
  them to Redis when running several API replicas.
- `MEMORY_ENCRYPTION_KEY` and `APPROVAL_SIGNING_KEY` fall back to values
  derived from `SECRET_KEY`; set dedicated secrets and rotate them in production.
- Email/CRM/messaging adapters are simulated; real providers need webhook
  signature verification and outbound allow-lists.
- No CSRF token on BFF mutations: SameSite=Lax + JSON content type covers
  the common cases, but add a double-submit token before cross-site embedding.
