# AetherOS project status

Branch: `feature/aetheros-agentic-os` (not merged, not pushed).
Built against `AETHEROS_Master_Blueprint.md` Phases 1–12 plus
`scripts/improvements.txt`. **No external AI API is called anywhere by default.**

## Done

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Multi-tenancy | ✅ (pre-existing) + hardening | role contexts, tenant isolation middleware, members API |
| 2 Business data | ✅ | products/inventory, segments/customers, knowledge base, 6-step onboarding, blueprint |
| 3 Durable workflows | ✅ | checkpoint per node, interrupts, retries, parallel nodes, resume, cancel, visualizer |
| 4 Goal planning | ✅ | intents, slots, clarification, risk, cost, preview/clarify/execute |
| 5 Multi-agent | ✅ | supervisor + 8 agents; sell_products, lead_to_sale, support_resolution, launch_business, executive_report |
| 6 Tools / MCP | ✅ | 19 tools, permission matrix, validation, idempotency, MCP JSON-RPC (HTTP + stdio) |
| 7 Policies / HITL | ✅ | policy engine, approval matrix, args-hash bound approvals, quality agent |
| 8 Memory | ✅ | write policies, encryption, TTL, provenance, recall, context budget |
| 9 Integrations / sales | ✅ (simulated adapters) | BANT scoring, routing, follow-ups, built-in CRM, outbox |
| 10 Analytics / evals | ✅ | 28 KPIs, anomalies, cost tracker, traces, 100-case eval suite |
| 11 Security | ✅ | API keys, refresh rotation, login throttle, PII redaction, audit chain, threat model |
| 12 A2A | ✅ | agent card, inbound tasks, registry, standalone partner agent, circuit breaker |
| Frontend | ✅ | 11 dashboard pages + login, BFF auth |
| Ops | ✅ | Alembic 002, CI workflow, seed script, Makefile targets, compose profile |

## Verification performed

- `pytest tests services/external-marketing-agent/tests`: **65 passed** (30 pre-existing + 35 new)
- `ruff check app tests services scripts`: clean
- `make eval`: all 5 suites pass
- Alembic 002: upgrade → downgrade → upgrade + `alembic check` on a throwaway pgvector container; existing rows get defaults
- Full API flow (onboarding → goal → workflow → approvals → completion, leads, tickets, memory, KPIs, audit verify) against real PostgreSQL
- Frontend: `tsc --noEmit`, `eslint`, `next build` clean; live HTTP run of login → goal → approval → completed workflow; refresh rotation and reuse detection through the BFF

## Not done / next steps

- Real provider adapters (SMTP/SendGrid, WhatsApp Business, HubSpot, Shopify) — interfaces exist, simulated implementations are used.
- LLM engine is wired but untested against a live provider (intentionally: no API use).
- API versioning (`/api/v1`) from `improvements.txt` was not applied, to avoid breaking existing clients and the Postman collection.
- mypy is not enabled in CI (the pre-existing code base is not type-clean).
- Redis-backed login throttle / A2A task store for multi-replica deployments.
- The new CI workflow has not run on GitHub yet (nothing was pushed).
