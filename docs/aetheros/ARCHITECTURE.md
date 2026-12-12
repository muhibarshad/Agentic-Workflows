# AetherOS architecture

AetherOS lives inside the existing FastAPI service (`app/`) and follows its
layering: **routers → services → repositories → models**. Everything new is
workspace-scoped.

## Request path

```mermaid
sequenceDiagram
  participant B as Browser
  participant N as Next.js BFF (/api/aos)
  participant A as FastAPI
  participant P as Planner
  participant W as Workflow engine
  participant X as Tool executor
  participant H as Human (approvals)
  B->>N: POST /api/aos/api/goals (cookie)
  N->>A: POST /api/goals (Bearer, from httpOnly cookie)
  A->>P: plan(goal, context snapshot)
  P-->>A: intent, slots, steps, risk, approval points
  B->>A: POST /api/goals/{id}/execute
  A->>W: start sell_products
  loop each node (checkpointed)
    W->>X: proposed action
    X->>X: permission → validation → idempotency → policy
    alt needs approval
      X-->>W: approval_required → Interrupt
      W-->>A: status = waiting_approval
      H->>A: POST /api/approvals/{id}/approve
      A->>W: resume from next node
      X->>X: verify args hash + HMAC + TTL, consume
    end
    X->>X: execute handler, ledger + audit
  end
```

## Key components

| Component | Module | Notes |
|-----------|--------|-------|
| Multi-tenancy | `app/models/_base.py`, `app/repositories/base.py`, `app/dependencies.py` | `WorkspaceScopedMixin` on every table; `WorkspaceScopedRepository` always filters by `workspace_id`; `WorkspaceCtx` / `AdminCtx` / `OwnerCtx` dependencies; `TenantIsolationMiddleware` rejects mismatched `X-Workspace-ID`. |
| Reasoning engine | `app/llm/structured.py` | `HeuristicEngine` (lexicons + templates, deterministic, $0) is the default. `LLMEngine` is used only when `AGENT_ENGINE=llm` **and** a key is configured. |
| Agents | `app/agents/*` | Pure functions of an immutable `AgentContext` snapshot. They *propose* actions limited to `allowed_tools`; they never touch the DB. Supervisor runs inventory ‖ marketing in parallel, then sales, and resolves conflicts. |
| Planner | `app/agents/planner_agent.py` | Intent classification, slot extraction (budgets like "1.5 lakh", "$500", "Rs 75,000"), blocking vs optional clarifying questions, step list with per-step risk, `must_not_execute`, cost estimate. |
| Workflow engine | `app/workflows/engine.py` | Small LangGraph-style `StateGraph`: conditional edges, `Interrupt` (approval/input), `WorkflowAbort`, `RetryPolicy`, `parallel_node`. `DBCheckpointer` persists state after every node, so a crashed worker resumes from `next_node`. |
| Tool layer | `app/tools/*`, `app/mcp/*` | Registry with MCP descriptors (JSON Schema input, annotations). `ToolExecutor` order: permission → pydantic validation → idempotency ledger → policy → approval → handler → `tool_calls` ledger + audit. |
| Policy | `app/policies/*` | Risk levels, approval matrix, rules (discount limit + hard cap, campaign budget threshold, bulk recipients, refunds, forbidden claims, argument injection, untrusted-agent sandbox). DENY > REQUIRE_APPROVAL > ALLOW. |
| Approvals | `app/services/approval_service.py` | Bound to `sha256(canonical args)`; HMAC-signed; TTL; single-use (`consumed`); HIGH/CRITICAL need owner/admin; changed args → `invalidated`. |
| Audit | `app/services/audit_service.py` | Per-workspace hash chain (`prev_hash` → `hash`), PII-redacted payloads, `/api/governance/audit/verify`. |
| Memory | `app/memory/*` | Write policies (PII needs explicit consent → Fernet-encrypted; agent experience → pending review; injection rejected), TTL per category, provenance, ranked recall, token-budgeted context assembly. |
| Knowledge | `app/services/knowledge_service.py`, `app/rag/embedding/local_embedder.py` | Local 384-dim feature-hashing embeddings + keyword hybrid search. Sources flagged for prompt injection are stored but never embedded or retrieved. |
| MCP | `app/mcp/protocol.py`, `app/routers/mcp.py`, `app/mcp/stdio.py` | JSON-RPC 2.0 `initialize`, `ping`, `tools/list`, `tools/call`, batches; HTTP (JWT or scoped API key) and stdio. |
| A2A | `app/a2a/*`, `app/routers/a2a.py`, `services/external-marketing-agent` | Agent card, `message/send`, `tasks/get`, `tasks/cancel`; client with retries + circuit breaker; card validation (HTTPS, auth scheme, host match). Marketing agent falls back to local generation if the partner is down. |
| Worker | `app/worker/tasks.py` | `execute_workflow_run` (when `WORKFLOW_EXECUTION_MODE=queue`), cron: approval expiry (15 min), memory expiry (daily), weekly KPI report. |
| Frontend | `frontend/src/app/(dashboard)/*`, `frontend/src/app/api/aos` | BFF pattern: tokens only in httpOnly cookies; catch-all proxy restricted to `api/` and `mcp/`; automatic refresh rotation. |

## Data model (migration `002_aetheros`)

`products`, `customer_segments`, `customers`, `knowledge_sources`,
`knowledge_chunks`, `leads`, `followup_tasks`, `campaigns`, `support_tickets`,
`goals`, `agent_configs`, `workflow_runs`, `workflow_checkpoints`,
`approval_requests`, `policy_decisions`, `audit_events`, `memory_entries`,
`kpi_records`, `usage_records`, `tool_calls`, `outbound_messages`, `api_keys`,
`refresh_tokens`, `external_agents` + new `business_profiles` columns
(`policies`, `integrations`, `goals`, `blueprint`, onboarding progress…).
The migration was verified on PostgreSQL (upgrade → downgrade → upgrade,
`alembic check` clean); CI repeats this on every push.

## Configuration

See the AetherOS block in `.env.example`. The important switches:

| Variable | Default | Meaning |
|----------|---------|---------|
| `AGENT_ENGINE` | `heuristic` | `llm` to use an LLM provider (needs a key) |
| `WORKFLOW_EXECUTION_MODE` | `inline` | `queue` hands runs to the ARQ worker |
| `APPROVAL_TTL_HOURS` | `24` | approval expiry |
| `MEMORY_ENCRYPTION_KEY` | derived | Fernet key for sensitive memory / partner API keys — set it in production |
| `AETHEROS_API_URL` (frontend) | `http://localhost:8000` | where the BFF proxy forwards |
