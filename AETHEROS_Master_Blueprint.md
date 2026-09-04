# AETHEROS — Master Project Blueprint
## From RAG Docs Platform to Agentic Business Operating System
### Complete Engineering Roadmap | Capstone Project Guide | AI Agency Foundation

---

> **Document Type:** Architecture & Execution Blueprint  
> **Version:** 1.0 — Foundation Phase  
> **Based On:** Current RAG Docs Platform (FastAPI + Next.js + pgvector + Redis + ARQ)  
> **Target:** Production-Grade Agentic Business OS for Small/New Businesses  

---

## 1. EXECUTIVE VISION & BUSINESS CASE

### 1.1 The Problem
Small and new businesses in emerging markets face a critical gap:
- They cannot afford enterprise CRM + Marketing Automation + Support + Inventory systems separately
- They hire 3-5 people for tasks that AI can automate (lead response, campaign drafting, support replies, inventory checks)
- Existing "AI tools" are fragmented chatbots with no business context, no memory, no approval gates, and no measurable ROI
- Business owners are not technical — they need natural language interfaces, not dashboards

### 1.2 The Solution: AetherOS
**AetherOS** is a reusable Agentic Business Operating System that transforms a business owner's natural-language goal into a measurable, approval-aware, multi-agent workflow across Marketing, Sales, Support, Inventory, Analytics, and Strategy.

### 1.3 Why This Is NOT Just Another Chatbot
| Feature | Typical AI Chatbot | AetherOS |
|---------|-------------------|----------|
| Business Context | None | Full business profile, products, policies, history |
| Memory | Session-only | Persistent business memory + customer memory + campaign history |
| Tools | Generic web search | MCP-connected business tools (CRM, email, inventory, analytics) |
| Approval | None | Risk-based human-in-the-loop (HITL) with invalidation on argument change |
| Workflow | Single-turn Q&A | Durable, checkpointed, multi-agent LangGraph workflows |
| Observability | Basic logs | Full traces, cost tracking, evaluation datasets, regression testing |
| Security | Basic API key | RBAC, cross-tenant isolation, prompt injection defense, audit trails |
| ROI | Unmeasurable | Response time, accuracy, cost-per-run, human correction rate |

### 1.4 Business Model (Future Agency Play)
- **Phase 1-3:** Open-source core (credibility, portfolio, GitHub stars)
- **Phase 4-6:** SaaS offering for local businesses (freemium -> paid tiers)
- **Phase 7+:** AI Implementation Agency — custom deployments per business with configuration fees

**Key Insight:** The *reusable platform* is the product. Each new business is a *configuration*, not a new codebase.

---

## 2. MARKET ANALYSIS & COMPETITIVE POSITIONING

### 2.1 Target Market
**Primary:** New and small businesses in Tier-2/3 cities in Pakistan, India, Bangladesh, UAE, Saudi Arabia
- E-commerce startups (Daraz sellers, Shopify stores)
- Service businesses (clinics, salons, consultancies)
- Local manufacturers/wholesalers expanding to D2C
- Solopreneurs and micro-SMEs (1-10 employees)

**Secondary:** Tech-enabled agencies who want to white-label AI operations for their clients

### 2.2 Competitive Landscape
| Competitor | Weakness | AetherOS Advantage |
|------------|----------|-------------------|
| **Zapier + ChatGPT** | No business context, no memory, no approval gates | Native business knowledge + policy layer |
| **HubSpot AI** | Expensive, Western-market focused, rigid workflows | Affordable, emerging-market pricing, flexible agents |
| **Custom AI Agencies** | Build from scratch per client, no reusability | Reusable platform + per-business configuration |
| **Local CRM Tools** | No AI, manual everything | Full agentic automation with human oversight |
| **Make.com / n8n** | Visual automation, not agentic reasoning | LLM-driven planning + autonomous execution |

### 2.3 Unique Value Proposition (UVP)
> "The only AI system that learns your business like an employee, asks before spending your money, and shows you exactly how much time and money it saved you."

### 2.4 Pricing Strategy (Future)
- **Free Tier:** 1 business, 3 agents, 50 runs/month, community support
- **Growth Tier ($49/month):** 1 business, all agents, 500 runs, email support
- **Agency Tier ($199/month):** 5 businesses, white-label, API access, priority support
- **Enterprise (Custom):** Unlimited businesses, on-premise, custom agents, SLA

---

## 3. ARCHITECTURE EVOLUTION STRATEGY

### 3.1 Current State (RAG Docs Platform)
You have a **solid foundation** that covers 40% of what AetherOS needs:

| Current Component | Reuse in AetherOS | Evolution Required |
|-------------------|-------------------|-------------------|
| FastAPI + Pydantic + SQLAlchemy | 100% reuse | Add multi-tenant (org/workspace) models |
| PostgreSQL + pgvector | 100% reuse | Add business, product, customer, campaign tables |
| Redis + ARQ Worker | 100% reuse | Add agent task queues, scheduled campaigns |
| JWT Auth + Argon2 | 100% reuse | Add RBAC, workspace isolation, API keys |
| Next.js 16 + Tailwind + shadcn | 100% reuse | Add onboarding wizard, agent dashboard, workflow visualizer |
| Vision Service | 80% reuse | Repurpose for product image analysis, document OCR |
| Crawl4AI + Ingestion | 50% reuse | Repurpose for competitor website analysis, product research |
| RAG Pipeline (retrieve + LLM) | 60% reuse | Evolve into agent reasoning + tool calling + memory retrieval |
| Langfuse + Sentry | 100% reuse | Add agent trace evaluation, cost tracking per run |

### 3.2 Target State (AetherOS) — Layered Architecture
```
LAYER 6: Governance & Security
  - RBAC, Policy Engine, Approval Matrix, Audit Trail, Cross-Tenant Isolation

LAYER 5: Observability & Evaluation
  - OpenTelemetry Traces, LangSmith/Langfuse, Evaluation Suite, KPI Dashboard, Cost Tracking

LAYER 4: Agent Runtime & Orchestration
  - LangGraph Runtime, Agent Registry, Supervisor, Goal Planner, Background Worker (ARQ)

LAYER 3: Context, Memory & Knowledge
  - Business Knowledge Base, Conversation Memory, Persistent Memory, Vector Store (pgvector), State Management

LAYER 2: Tools & Integrations (MCP + A2A)
  - Business Data MCP, Business Actions MCP, External Integrations, A2A Adapter, Webhooks

LAYER 1: Platform Foundation (Your Current Stack)
  - FastAPI API, Next.js Frontend, PostgreSQL + pgvector, Redis, ARQ Worker
```

### 3.3 Evolution Philosophy
**Don't rebuild — evolve.** Your RAG platform already has async FastAPI, DB migrations, vector search, background workers, auth, and frontend framework.

**What you ADD (the agentic layer):**
- Multi-tenancy (org/workspace isolation)
- LangGraph for workflow orchestration
- MCP tool servers
- Agent-specific memory policies
- Human-in-the-loop approval system
- Evaluation and benchmarking suite
- Business domain models (products, customers, campaigns, leads)


---

## 4. COMPLETE FOLDER STRUCTURE (Current -> Target)

```
aetheros/                              # <- Renamed from rag-docs-platform
|
|-- apps/
|   |-- api/                           # <- Your current app/ evolved
|   |   |-- main.py                    # FastAPI factory (add agent routers)
|   |   |-- config.py                  # Add: AGENT_MODEL, MCP_SERVERS, A2A_CONFIG
|   |   |-- database.py                # Keep as-is (add new models)
|   |   |-- dependencies.py            # Add: get_current_workspace, require_permission
|   |   |
|   |   |-- core/                      # Keep existing, extend:
|   |   |   |-- security.py            # Add: RBAC, API key auth, workspace scoping
|   |   |   |-- exceptions.py          # Add: PolicyViolation, ApprovalRequired
|   |   |   |-- logging.py             # Keep (structured JSON logs)
|   |   |   |-- middleware.py          # Add: tenant isolation middleware
|   |   |   |-- rate_limiter.py        # Keep (per-organization rate limits)
|   |   |
|   |   |-- models/                    # EVOLUTION: Add business domain tables
|   |   |   |-- __init__.py            # Import all (Alembic auto-detect)
|   |   |   |-- user.py                # Keep (add: role, workspace_id)
|   |   |   |-- workspace.py           # NEW: Organization/tenant isolation
|   |   |   |-- business_profile.py    # NEW: Industry, location, currency, model
|   |   |   |-- product.py             # NEW: Catalog, variants, inventory, margins
|   |   |   |-- customer.py            # NEW: Customer segments, personas, history
|   |   |   |-- lead.py                # NEW: Lead enrichment, scoring, status
|   |   |   |-- campaign.py            # NEW: Marketing campaigns, content, calendar
|   |   |   |-- conversation.py        # NEW: Support tickets, messages, classification
|   |   |   |-- knowledge_source.py    # NEW: Business docs, policies, brand voice
|   |   |   |-- memory.py              # NEW: Agent memory entries with policies
|   |   |   |-- agent.py               # NEW: Agent registry, versions, config
|   |   |   |-- workflow.py            # NEW: Workflow definitions, versions, runs
|   |   |   |-- workflow_run.py        # NEW: Checkpointed execution state
|   |   |   |-- approval_request.py    # NEW: HITL approval queue
|   |   |   |-- policy_decision.py     # NEW: Policy engine audit log
|   |   |   |-- audit_event.py         # NEW: Comprehensive audit trail
|   |   |   |-- kpi.py                 # NEW: Business KPIs, usage records
|   |   |
|   |   |-- schemas/                   # EVOLUTION: Business domain schemas
|   |   |   |-- auth.py                # Keep (add: WorkspaceResponse)
|   |   |   |-- business.py            # NEW: BusinessProfileCreate/Update/Response
|   |   |   |-- product.py             # NEW: ProductCreate/Response, InventoryCheck
|   |   |   |-- customer.py            # NEW: CustomerCreate/Response, Segment
|   |   |   |-- lead.py                # NEW: LeadCreate/Enrich/Qualify/Response
|   |   |   |-- campaign.py            # NEW: CampaignCreate/Response, ContentDraft
|   |   |   |-- conversation.py        # NEW: MessageCreate/Response, Classification
|   |   |   |-- goal.py                # NEW: GoalRequest, PlanResponse, Clarification
|   |   |   |-- workflow.py            # NEW: WorkflowRunRequest, RunStatusResponse
|   |   |   |-- approval.py            # NEW: ApprovalRequest/Response/Action
|   |   |   |-- agent.py               # NEW: AgentConfig, AgentRunResponse
|   |   |
|   |   |-- repositories/              # EVOLUTION: Business domain repos
|   |   |   |-- user_repository.py     # Keep (add: workspace scoping)
|   |   |   |-- workspace_repository.py # NEW: CRUD for workspaces
|   |   |   |-- business_repository.py  # NEW: Business profile CRUD
|   |   |   |-- product_repository.py   # NEW: Product catalog + inventory
|   |   |   |-- customer_repository.py  # NEW: Customer + segment CRUD
|   |   |   |-- lead_repository.py      # NEW: Lead lifecycle management
|   |   |   |-- campaign_repository.py  # NEW: Campaign + content drafts
|   |   |   |-- conversation_repository.py # NEW: Support conversations
|   |   |   |-- knowledge_repository.py # NEW: Knowledge base CRUD
|   |   |   |-- memory_repository.py    # NEW: Memory read/write with policies
|   |   |   |-- workflow_repository.py  # NEW: Workflow + run persistence
|   |   |   |-- approval_repository.py  # NEW: Approval queue management
|   |   |   |-- audit_repository.py     # NEW: Audit trail logging
|   |   |
|   |   |-- services/                  # EVOLUTION: Agent + business services
|   |   |   |-- auth_service.py        # Keep (add: workspace auth)
|   |   |   |-- business_service.py    # NEW: Onboarding + profile management
|   |   |   |-- product_service.py     # NEW: Catalog + inventory logic
|   |   |   |-- customer_service.py    # NEW: Customer segmentation
|   |   |   |-- lead_service.py        # NEW: Lead enrichment + scoring
|   |   |   |-- campaign_service.py    # NEW: Campaign orchestration
|   |   |   |-- support_service.py     # NEW: Support classification + routing
|   |   |   |-- goal_service.py        # NEW: NL goal -> plan + risk assessment
|   |   |   |-- workflow_service.py    # NEW: Workflow execution + state mgmt
|   |   |   |-- approval_service.py    # NEW: Approval matrix + HITL logic
|   |   |   |-- policy_service.py      # NEW: Business policy enforcement
|   |   |   |-- memory_service.py      # NEW: Memory read/write policies
|   |   |   |-- analytics_service.py   # NEW: KPI calculation + reporting
|   |   |
|   |   |-- routers/                   # EVOLUTION: Business API endpoints
|   |   |   |-- auth.py                # Keep (add: workspace endpoints)
|   |   |   |-- business.py            # NEW: Onboarding + profile APIs
|   |   |   |-- products.py            # NEW: Product catalog APIs
|   |   |   |-- customers.py           # NEW: Customer management APIs
|   |   |   |-- leads.py               # NEW: Lead management APIs
|   |   |   |-- campaigns.py           # NEW: Campaign management APIs
|   |   |   |-- support.py             # NEW: Support ticket APIs
|   |   |   |-- goals.py               # NEW: Goal -> plan APIs
|   |   |   |-- workflows.py           # NEW: Workflow run + status APIs
|   |   |   |-- approvals.py           # NEW: Approval queue APIs
|   |   |   |-- analytics.py           # NEW: KPI + reporting APIs
|   |   |   |-- documents.py           # Keep (repurpose for knowledge upload)
|   |   |
|   |   |-- agents/                    # NEW: Agent definitions & logic
|   |   |   |-- __init__.py            # Agent registry + factory
|   |   |   |-- base.py                # Abstract Agent base class
|   |   |   |-- onboarding_agent.py    # Business profile collection + blueprint
|   |   |   |-- planner_agent.py       # NL goal -> structured plan + risk
|   |   |   |-- supervisor_agent.py    # Orchestration + delegation + retry
|   |   |   |-- marketing_agent.py     # Campaigns, content, audience research
|   |   |   |-- sales_agent.py         # Lead enrichment, qualification, scoring
|   |   |   |-- support_agent.py       # Classification, KB retrieval, draft replies
|   |   |   |-- inventory_agent.py     # Product lookup, stock checks, margins
|   |   |   |-- analytics_agent.py     # Metrics, anomalies, executive summaries
|   |   |   |-- quality_agent.py       # Output validation, policy compliance
|   |   |
|   |   |-- workflows/                 # NEW: LangGraph workflow definitions
|   |   |   |-- __init__.py            # Workflow registry
|   |   |   |-- base.py                # Base workflow class with checkpoints
|   |   |   |-- sell_products.py       # "Sell my products" workflow graph
|   |   |   |-- lead_to_sale.py        # Lead capture -> qualification -> CRM
|   |   |   |-- support_resolution.py  # Ticket -> classify -> resolve -> escalate
|   |   |   |-- launch_business.py     # Full onboarding -> blueprint -> setup
|   |   |   |-- executive_report.py    # Weekly KPI + anomaly + recommendations
|   |   |
|   |   |-- rag/                       # Keep existing, repurpose:
|   |   |   |-- embedding/             # Keep (business doc embeddings)
|   |   |   |-- ingestion/             # Keep (knowledge source ingestion)
|   |   |   |-- retrieval/             # Keep (semantic search for agents)
|   |   |   |-- vectorstores/          # Keep (pgvector for business docs)
|   |   |   |-- pipelines/             # Keep (query pipeline for support agent)
|   |   |
|   |   |-- llm/                       # Keep existing, extend:
|   |   |   |-- llm_client.py          # Keep (add: structured output mode)
|   |   |   |-- providers.py           # Keep (add: Claude, local models)
|   |   |   |-- structured.py          # NEW: Pydantic-structured LLM outputs
|   |   |
|   |   |-- prompts/                   # Keep existing, extend:
|   |   |   |-- system_prompt.py       # Keep (agent behavior prompts)
|   |   |   |-- rag_prompt.py          # Keep (support KB retrieval)
|   |   |   |-- planner_prompt.py      # NEW: Goal planning + clarification
|   |   |   |-- marketing_prompt.py    # NEW: Campaign + content generation
|   |   |   |-- sales_prompt.py        # NEW: Lead qualification + scoring
|   |   |   |-- support_prompt.py      # NEW: Support classification + reply
|   |   |   |-- quality_prompt.py      # NEW: Policy compliance checking
|   |   |
|   |   |-- memory/                    # NEW: Context & memory engineering
|   |   |   |-- __init__.py
|   |   |   |-- context_assembler.py   # Assemble context for current run
|   |   |   |-- memory_manager.py      # Read/write with persistence policies
|   |   |   |-- memory_policies.py     # Rules: what to store, where, for how long
|   |   |   |-- provenance.py          # Track source of every memory fact
|   |   |
|   |   |-- tools/                     # NEW: Tool registry & management
|   |   |   |-- __init__.py            # Tool registry + factory
|   |   |   |-- registry.py            # Central tool catalog with metadata
|   |   |   |-- permissions.py         # Tool permission matrix (READ/WRITE/EXECUTE)
|   |   |   |-- validator.py           # Tool argument validation
|   |   |   |-- audit.py               # Tool call audit logging
|   |   |
|   |   |-- mcp/                       # NEW: MCP server implementations
|   |   |   |-- __init__.py
|   |   |   |-- server_manager.py      # MCP server lifecycle management
|   |   |   |-- business_data/         # MCP: Business Data Server
|   |   |   |   |-- server.py          # FastMCP server definition
|   |   |   |   |-- tools.py           # get_profile, list_products, check_inventory
|   |   |   |   |-- schemas.py         # MCP tool input/output schemas
|   |   |   |-- business_actions/      # MCP: Business Actions Server
|   |   |       |-- server.py          # FastMCP server definition
|   |   |       |-- tools.py           # create_campaign, update_crm, draft_reply
|   |   |       |-- schemas.py         # MCP tool input/output schemas
|   |   |
|   |   |-- a2a/                       # NEW: A2A (Agent-to-Agent) protocol
|   |   |   |-- __init__.py
|   |   |   |-- adapter.py             # A2A client adapter for external agents
|   |   |   |-- agent_card.py          # Agent card generation + validation
|   |   |   |-- task_manager.py        # A2A task lifecycle (send/receive/result)
|   |   |   |-- schemas.py             # A2A protocol message schemas
|   |   |
|   |   |-- policies/                  # NEW: Business policy engine
|   |   |   |-- __init__.py
|   |   |   |-- engine.py              # Policy evaluation engine
|   |   |   |-- rules.py               # Business rule definitions
|   |   |   |-- risk_classifier.py     # Risk level classification (Low/Med/High/Critical)
|   |   |   |-- approval_matrix.py     # Action -> Risk -> Approval Required mapping
|   |   |
|   |   |-- evaluations/               # NEW: Agent evaluation suite
|   |   |   |-- __init__.py
|   |   |   |-- datasets/              # Golden test datasets (JSONL)
|   |   |   |-- metrics.py             # Evaluation metrics (accuracy, groundedness)
|   |   |   |-- runner.py              # Batch evaluation runner
|   |   |   |-- reports.py             # Evaluation report generation
|   |   |
|   |   |-- worker/                    # Keep existing, extend:
|   |   |   |-- tasks.py               # Add: campaign_schedule, report_generate
|   |   |   |-- schedules.py           # NEW: Cron-like scheduling for agents
|   |   |
|   |   |-- observability/             # Keep existing, extend:
|   |   |   |-- __init__.py            # Add: agent trace initialization
|   |   |   |-- providers/             # Add: LangSmith adapter, custom spans
|   |   |
|   |   |-- utils/                     # Keep existing
|   |       |-- text.py                # Keep
|   |       |-- tokens.py              # Keep
|   |       |-- markdown.py            # Keep
|   |
|   |-- worker/                        # <- Your current ARQ worker (extended)
|   |   |-- main.py                    # Worker entrypoint (add agent tasks)
|   |   |-- tasks.py                   # Add: agent_workflow_run, campaign_dispatch
|   |
|   |-- web/                           # <- Your current frontend (evolved)
|       |-- src/
|       |   |-- app/
|       |   |   |-- layout.tsx         # Keep (add: workspace provider)
|       |   |   |-- page.tsx           # Keep (landing page)
|       |   |   |-- (dashboard)/       # Route group
|       |   |   |   |-- layout.tsx     # Dashboard shell (sidebar, header)
|       |   |   |   |-- page.tsx       # Dashboard home (KPI cards)
|       |   |   |   |-- onboarding/    # NEW: 6-step onboarding wizard
|       |   |   |   |   |-- page.tsx
|       |   |   |   |-- business/      # NEW: Business profile management
|       |   |   |   |-- products/      # NEW: Product catalog + inventory
|       |   |   |   |-- customers/     # NEW: Customer management
|       |   |   |   |-- leads/         # NEW: Lead pipeline
|       |   |   |   |-- campaigns/     # NEW: Campaign management
|       |   |   |   |-- support/       # NEW: Support tickets
|       |   |   |   |-- goals/         # NEW: Natural language command center
|       |   |   |   |-- workflows/     # NEW: Workflow runs + visualizer
|       |   |   |   |-- approvals/     # NEW: Approval queue + actions
|       |   |   |   |-- analytics/     # NEW: KPI dashboard + reports
|       |   |   |
|       |   |   |-- api/               # API routes
|       |   |       |-- auth/          # Keep
|       |   |       |-- webhooks/      # NEW: External platform webhooks
|       |   |
|       |   |-- components/
|       |   |   |-- ui/                # Keep (shadcn components)
|       |   |   |-- app-nav.tsx        # Keep (add: workspace switcher)
|       |   |   |-- providers.tsx      # Keep (add: workspace context)
|       |   |   |-- theme-toggle.tsx   # Keep
|       |   |
|       |   |-- features/
|       |   |   |-- onboarding/        # NEW: Onboarding feature module
|       |   |   |   |-- components/    # Step forms, blueprint preview
|       |   |   |   |-- hooks/         # use-onboarding, use-business-profile
|       |   |   |   |-- lib/           # Onboarding validation schemas
|       |   |   |-- goals/             # NEW: Goal command center
|       |   |   |   |-- components/    # NL input, plan preview, approval modal
|       |   |   |   |-- hooks/         # use-goal-planning, use-approval
|       |   |   |   |-- lib/           # Goal schemas, plan types
|       |   |   |-- workflows/         # NEW: Workflow visualization
|       |   |   |   |-- components/    # React Flow graph, status nodes
|       |   |   |   |-- hooks/         # use-workflow-run, use-realtime-status
|       |   |   |   |-- lib/           # Workflow types, graph helpers
|       |   |   |-- approvals/         # NEW: Approval queue
|       |   |   |   |-- components/    # Approval card, action buttons
|       |   |   |   |-- hooks/         # use-approvals, use-approval-action
|       |   |   |   |-- lib/           # Approval types
|       |   |   |-- analytics/         # NEW: KPI dashboard
|       |   |   |   |-- components/    # Metric cards, charts, report viewer
|       |   |   |   |-- hooks/         # use-kpis, use-reports
|       |   |   |   |-- lib/           # KPI types, chart configs
|       |   |   |-- vision/            # Keep existing (repurpose for product images)
|       |   |
|       |   |-- lib/
|       |       |-- env.ts             # Keep (add: new env vars)
|       |       |-- utils.ts           # Keep
|       |       |-- api/               # Keep (add: new API types)
|       |
|       |-- package.json               # Keep (add: react-flow, recharts)
|       |-- ...                        # Keep existing config files
|
|-- services/                          # NEW: Microservices (optional, Phase 12)
|   |-- external-marketing-agent/      # A2A-compatible external agent
|   |   |-- app/
|   |   |   |-- main.py                # FastAPI app
|   |   |   |-- agent_card.json        # /.well-known/agent-card.json
|   |   |   |-- skills/                # Marketing-specific skills
|   |   |-- Dockerfile
|   |   |-- pyproject.toml
|   |-- ...                            # Future: external sales agent, etc.
|
|-- packages/                          # Keep existing, extend:
|   |-- platform_observability/        # Keep (add: agent trace helpers)
|       |-- ...
|
|-- alembic/                           # Keep existing (add new migrations)
|   |-- env.py                         # Keep
|   |-- versions/                      # Add: business domain migrations
|
|-- tests/                             # Keep existing, extend:
|   |-- conftest.py                    # Keep (add: workspace fixtures)
|   |-- test_auth.py                   # Keep
|   |-- test_business.py               # NEW: Business onboarding tests
|   |-- test_products.py               # NEW: Product + inventory tests
|   |-- test_leads.py                  # NEW: Lead management tests
|   |-- test_campaigns.py              # NEW: Campaign workflow tests
|   |-- test_support.py                # NEW: Support agent tests
|   |-- test_goals.py                  # NEW: Goal planning tests
|   |-- test_workflows.py              # NEW: Workflow execution tests
|   |-- test_approvals.py              # NEW: Approval system tests
|   |-- test_policies.py               # NEW: Policy engine tests
|   |-- test_memory.py                 # NEW: Memory management tests
|   |-- test_mcp.py                    # NEW: MCP server tests
|   |-- test_a2a.py                    # NEW: A2A protocol tests
|   |-- test_evaluations.py            # NEW: Evaluation suite tests
|   |-- test_security.py               # NEW: Security + tenant isolation tests
|
|-- evaluations/                       # NEW: Evaluation datasets
|   |-- goal_planning/                 # Golden tests for planner agent
|   |-- sales/                         # Lead qualification test cases
|   |-- support/                       # Support classification test cases
|   |-- security/                      # Prompt injection + adversarial tests
|
|-- scripts/                           # Keep existing, extend:
|   |-- dev-up.sh                      # Keep (add: MCP servers)
|   |-- dev-down.sh                    # Keep
|   |-- seed_business.py               # NEW: Seed demo business data
|   |-- seed_evaluations.py            # NEW: Seed evaluation datasets
|
|-- docker-compose.yml                 # Keep (add: MCP services, Grafana)
|-- Dockerfile                         # Keep
|-- Makefile                           # Keep (add: agent, eval, mcp commands)
|-- pyproject.toml                     # Keep (add: langgraph, mcp, a2a deps)
|-- .env.example                       # Keep (add: agent config vars)
|-- README.md                          # Update: AetherOS documentation
|-- ARCHITECTURE.md                    # NEW: Architecture decision records
|-- THREAT_MODEL.md                    # NEW: Security threat model
|-- EVALUATION_STRATEGY.md             # NEW: Evaluation methodology
|-- PROJECT_STATUS.md                  # NEW: Living project status document
```


---

## 5. PHASE-BY-PHASE ENGINEERING ROADMAP

> **Rule:** No code in this document. Each phase specifies WHAT to build, WHY it matters, WHAT CONCEPTS to master, and WHICH FILES to create/modify. Code comes later, phase by phase, on your command.

---

### PHASE 0 — Strategic Foundation (Week 0)
**Objective:** Before writing code, establish the product mind, architecture mind, and business analyst mind.

**Deliverables (Non-Code):**
- Complete this blueprint document (you are reading it)
- Define 3 imaginary but realistic businesses for testing:
  1. *GlowSkincare* — Lahore-based D2C skincare brand (your primary demo)
  2. *TechFix* — Karachi computer repair service
  3. *OrganicBazaar* — Islamabad organic grocery delivery
- Write detailed business profiles for each (products, prices, customers, policies)
- Create a "Golden Workflow" document: the exact steps "GlowSkincare" would take to launch a campaign
- Define your evaluation criteria: What does "success" mean for each agent?

**Concepts to Master:**
- Agentic AI vs. Traditional AI (difference in autonomy, memory, tools, planning)
- Multi-agent systems (specialization vs. generalization, communication patterns)
- Business analysis fundamentals (customer persona, value chain, unit economics)
- ROI measurement in AI systems (cost per inference, human time saved, error rates)

**Mindset Shift:**
> You are not building a "chatbot with more features." You are building an **operating system** where AI agents are the processes, business knowledge is the filesystem, and human approval is the kernel privilege system.

---

### PHASE 1 — Platform Foundation & Multi-Tenancy (Week 1)
**Objective:** Evolve your single-user RAG system into a multi-tenant, workspace-aware platform.

**Why This Matters First:**
Without multi-tenancy, you cannot serve multiple businesses. Without workspace isolation, you cannot guarantee data security. This is the foundation everything else stands on.

**Files to Create/Modify:**

| File | Action | Purpose |
|------|--------|---------|
| `app/models/workspace.py` | **CREATE** | Organization/tenant model (id, name, slug, plan, settings) |
| `app/models/user.py` | **MODIFY** | Add: workspace_id, role (owner/admin/member), permissions |
| `app/models/business_profile.py` | **CREATE** | Business identity, industry, location, currency, model |
| `app/schemas/business.py` | **CREATE** | Pydantic schemas for business CRUD |
| `app/repositories/workspace_repository.py` | **CREATE** | Workspace CRUD with ownership checks |
| `app/repositories/business_repository.py` | **CREATE** | Business profile persistence |
| `app/services/business_service.py` | **CREATE** | Business logic: create workspace + default business profile |
| `app/core/security.py` | **MODIFY** | Add: workspace scoping to JWT claims, permission checks |
| `app/dependencies.py` | **MODIFY** | Add: `get_current_workspace()`, `require_permission()` |
| `app/routers/auth.py` | **MODIFY** | Add: workspace creation, workspace switch, invite member |
| `alembic/versions/001_add_workspace_and_business.py` | **CREATE** | Database migration |

**Concepts to Master:**
- Multi-tenancy patterns (shared database, shared schema with tenant_id vs. separate schema)
- RBAC (Role-Based Access Control)
- Row-Level Security (RLS) in PostgreSQL
- JWT claims and scoping (how to embed workspace context in tokens)
- Database migration strategies (backward-compatible changes)

**Business Value:**
Enables the platform to serve multiple businesses from a single deployment. This is what makes it a "platform" rather than a "project."

**Testing Requirement:**
- Test: User A cannot access User B's workspace data
- Test: Role-based restrictions (member cannot delete workspace)
- Test: JWT token correctly encodes workspace context

---

### PHASE 2 — Business Onboarding Engine (Week 2)
**Objective:** Build the 6-step onboarding wizard that converts a business owner's input into a structured Business Operating Blueprint.

**Why This Matters:**
The onboarding agent is your "first impression." It demonstrates that the system *understands* the business before acting. This is what separates agentic systems from generic AI.

**Files to Create/Modify:**

| File | Action | Purpose |
|------|--------|---------|
| `app/agents/onboarding_agent.py` | **CREATE** | Core agent: collects info, identifies gaps, generates blueprint |
| `app/models/product.py` | **CREATE** | Product catalog: name, description, price, cost, margin, inventory |
| `app/models/customer.py` | **CREATE** | Customer segments, personas, geography, language |
| `app/models/knowledge_source.py` | **CREATE** | Uploaded documents, policies, brand voice guidelines |
| `app/schemas/product.py` | **CREATE** | Product CRUD schemas |
| `app/schemas/customer.py` | **CREATE** | Customer segment schemas |
| `app/repositories/product_repository.py` | **CREATE** | Product catalog persistence |
| `app/repositories/customer_repository.py` | **CREATE** | Customer data persistence |
| `app/repositories/knowledge_repository.py` | **CREATE** | Knowledge base CRUD |
| `app/services/business_service.py` | **MODIFY** | Add: onboarding flow orchestration, blueprint generation |
| `app/services/product_service.py` | **CREATE** | Product catalog management |
| `app/services/customer_service.py` | **CREATE** | Customer segmentation logic |
| `app/routers/business.py` | **CREATE** | Onboarding APIs: step-by-step save, blueprint generate |
| `app/routers/products.py` | **CREATE** | Product catalog APIs |
| `app/routers/customers.py` | **CREATE** | Customer management APIs |
| `frontend/src/app/(dashboard)/onboarding/` | **CREATE** | 6-step React wizard UI |
| `frontend/src/features/onboarding/` | **CREATE** | Onboarding components, hooks, validation |
| `alembic/versions/002_add_products_customers_knowledge.py` | **CREATE** | Migration |

**The 6 Onboarding Steps (UI + API):**
1. **Business Identity** — Name, industry, location, currency, website
2. **Products/Services** — Name, description, price, cost, margin, inventory, variants
3. **Customers** — Target market, geography, persona, language, pain points
4. **Policies** — Refund policy, discount limits, communication tone, approval thresholds
5. **Integrations** — Email, CRM, e-commerce platform (placeholder for now)
6. **Goals** — Revenue target, lead target, budget, timeline, success criteria

**Blueprint Output Schema:**
```json
{
  "business_profile": { "name": "GlowSkincare", "industry": "beauty" },
  "departments_enabled": ["marketing", "sales", "support", "inventory", "analytics"],
  "products": [...],
  "customer_segments": [...],
  "policies": [...],
  "recommended_agents": ["marketing", "sales", "support"],
  "recommended_workflows": ["sell_products", "lead_to_sale"],
  "required_integrations": ["email", "crm"],
  "kpis": ["lead_response_time", "campaign_roi", "support_satisfaction"],
  "missing_information": ["competitor_analysis", "seasonal_trends"]
}
```

**Concepts to Master:**
- Conversational form design (progressive disclosure, validation per step)
- Structured output generation (forcing LLM to return valid JSON)
- Knowledge base initialization (vectorizing business documents)
- Business model canvas concepts (value proposition, customer segments, revenue streams)

**Business Value:**
Transforms a 2-hour manual setup into a 10-minute guided conversation. The blueprint becomes the "source of truth" for all agent behavior.

**Testing Requirement:**
- Test: Incomplete onboarding identifies missing fields
- Test: Blueprint generation produces valid JSON with all required keys
- Test: Product margin calculation is mathematically correct
- Test: Knowledge source upload triggers vector embedding

---

### PHASE 3 — Agent Runtime & LangGraph Foundation (Week 3)
**Objective:** Establish the core agent execution engine using LangGraph with state persistence, checkpoints, and interrupt patterns.

**Why This Matters:**
This is the "kernel" of your operating system. Without durable state and checkpointing, workflows cannot survive restarts, cannot pause for human approval, and cannot be debugged.

**Files to Create/Modify:**

| File | Action | Purpose |
|------|--------|---------|
| `app/agents/base.py` | **CREATE** | Abstract Agent class: run(), state, config |
| `app/workflows/base.py` | **CREATE** | Base workflow: checkpointing, state management, resume |
| `app/models/agent.py` | **CREATE** | Agent registry: name, version, config, enabled status |
| `app/models/workflow.py` | **CREATE** | Workflow definitions: name, version, graph structure |
| `app/models/workflow_run.py` | **CREATE** | Workflow execution instances: status, state, checkpoints |
| `app/models/workflow_checkpoint.py` | **CREATE** | Individual checkpoints for resumability |
| `app/schemas/workflow.py` | **CREATE** | Workflow run request/response schemas |
| `app/schemas/agent.py` | **CREATE** | Agent config schemas |
| `app/repositories/workflow_repository.py` | **CREATE** | Workflow + run persistence |
| `app/services/workflow_service.py` | **CREATE** | Workflow execution, state management, resume logic |
| `app/memory/context_assembler.py` | **CREATE** | Assemble business context for agent runs |
| `app/routers/workflows.py` | **CREATE** | Workflow trigger, status, resume APIs |
| `app/worker/tasks.py` | **MODIFY** | Add: `execute_workflow_run()` ARQ task |
| `alembic/versions/003_add_agents_workflows.py` | **CREATE** | Migration |

**LangGraph Concepts to Master:**
- **StateGraph:** Defining nodes (agent steps) and edges (transitions)
- **Checkpointing:** Saving state after every node (enables resume after crash/approval)
- **Interrupt Pattern:** `interrupt()` to pause workflow for human input
- **Conditional Edges:** Routing logic (if risk > threshold -> approval node)
- **Parallel Execution:** Running independent agents simultaneously
- **Retry Logic:** `retry_policy` for failed nodes (exponential backoff)
- **Streaming:** Real-time updates to frontend via SSE/WebSocket

**Sample Graph Structure ("Sell Products" Workflow):**
```
[START] -> [Load Business Context] -> [Parse Goal]
    |
[Clarification Needed?] --YES-> [Ask Clarifying Questions] -> [WAIT FOR HUMAN]
    | NO
[Generate Plan] -> [Risk Assessment] -> [Policy Check]
    |
[Approval Required?] --YES-> [Create Approval Request] -> [WAIT FOR APPROVAL]
    | NO
[Supervisor] -> [Parallel: Marketing Agent + Inventory Agent + Sales Agent]
    |
[Aggregate Results] -> [Quality Check] -> [Action Approval?]
    |
[Execute Actions] -> [Calculate KPIs] -> [Generate Report] -> [END]
```

**Business Value:**
Transforms a simple prompt-response into a durable, observable, resumable business process. This is what makes it "enterprise-grade."

**Testing Requirement:**
- Test: Workflow survives simulated crash and resumes from checkpoint
- Test: Interrupt pattern correctly pauses and resumes
- Test: Conditional edges route correctly based on state
- Test: Parallel execution completes before aggregation

---

### PHASE 4 — Goal Planner Agent (Week 4)
**Objective:** Build the natural language command center that converts business goals into structured, risk-aware execution plans.

**Why This Matters:**
This is the "user interface" for the entire system. Business owners don't think in APIs — they think in goals. The planner agent is the translator between human intent and machine execution.

**Files to Create/Modify:**

| File | Action | Purpose |
|------|--------|---------|
| `app/agents/planner_agent.py` | **CREATE** | NL goal -> structured plan + clarifying questions |
| `app/prompts/planner_prompt.py` | **CREATE** | System prompt for goal planning behavior |
| `app/models/goal.py` | **CREATE** | Goal storage: natural_language, structured_plan, status |
| `app/schemas/goal.py` | **CREATE** | GoalRequest, PlanResponse, ClarificationQuestion |
| `app/repositories/goal_repository.py` | **CREATE** | Goal persistence |
| `app/services/goal_service.py` | **CREATE** | Goal parsing, plan generation, risk estimation |
| `app/policies/risk_classifier.py` | **CREATE** | Classify plan risk level (Low/Medium/High/Critical) |
| `app/routers/goals.py` | **CREATE** | Goal submission, plan preview, clarification APIs |
| `frontend/src/app/(dashboard)/goals/` | **CREATE** | NL command center UI |
| `frontend/src/features/goals/` | **CREATE** | Goal input, plan preview, approval modal components |

**Planner Agent Behavior:**
1. **Receive:** Natural language goal (e.g., "Sell my products in Lahore with 100k budget")
2. **Analyze:** Load business context (products, policies, past campaigns)
3. **Identify Gaps:** What information is missing? (specific products? timeline? channels?)
4. **Generate Clarifying Questions:** "Which specific products?" "Which channels — Instagram or WhatsApp?" "What duration?"
5. **Generate Structured Plan:**
   - Required agents: [marketing, sales, inventory, analytics]
   - Required tools: [create_campaign, check_inventory, update_crm]
   - Estimated cost: 15,000 PKR (API calls + compute)
   - Estimated time: 3 days
   - Risk level: Medium (campaign creation requires approval)
   - KPIs: [leads_generated, conversion_rate, cost_per_lead]
6. **Present:** Plan preview with risk badge, cost estimate, and "Approve & Execute" button

**Concepts to Master:**
- Intent classification (what does the user actually want?)
- Slot filling (extracting required parameters from NL)
- Plan generation with LLM (structured JSON output)
- Risk estimation heuristics (what makes an action risky?)
- Cost estimation (token counting x model pricing)

**Business Value:**
Transforms vague business desires into actionable, measurable, approval-aware plans. Reduces "analysis paralysis" for business owners.

**Testing Requirement:**
- Test: Ambiguous goal generates clarifying questions
- Test: Complete goal generates valid plan with all required fields
- Test: Risk classifier correctly flags high-risk actions (bulk email, payment)
- Test: Cost estimation is within 20% of actual cost

---

### PHASE 5 — Supervisor & Specialist Agents (Week 5)
**Objective:** Build the agent hierarchy: one supervisor that delegates to specialist agents (marketing, sales, support, inventory, analytics).

**Why This Matters:**
Monolithic agents fail at complex tasks. Specialization allows each agent to master its domain. The supervisor ensures coordination, conflict resolution, and graceful degradation.

**Files to Create/Modify:**

| File | Action | Purpose |
|------|--------|---------|
| `app/agents/supervisor_agent.py` | **CREATE** | Delegation, aggregation, conflict resolution, retry |
| `app/agents/marketing_agent.py` | **CREATE** | Campaigns, content, audience research, positioning |
| `app/agents/sales_agent.py` | **CREATE** | Lead enrichment, qualification, scoring, follow-ups |
| `app/agents/support_agent.py` | **CREATE** | Classification, KB retrieval, draft replies, escalation |
| `app/agents/inventory_agent.py` | **CREATE** | Product lookup, stock checks, margin validation |
| `app/agents/analytics_agent.py` | **CREATE** | Metrics collection, anomaly detection, summaries |
| `app/prompts/marketing_prompt.py` | **CREATE** | Marketing-specific system prompts |
| `app/prompts/sales_prompt.py` | **CREATE** | Sales-specific system prompts |
| `app/prompts/support_prompt.py` | **CREATE** | Support-specific system prompts |
| `app/workflows/sell_products.py` | **CREATE** | Complete "Sell Products" workflow graph |
| `app/workflows/lead_to_sale.py` | **CREATE** | Lead capture -> qualification -> CRM workflow |
| `app/workflows/support_resolution.py` | **CREATE** | Support ticket resolution workflow |
| `app/services/campaign_service.py` | **CREATE** | Campaign orchestration logic |
| `app/services/lead_service.py` | **CREATE** | Lead lifecycle management |
| `app/services/support_service.py` | **CREATE** | Support ticket routing + resolution |
| `app/routers/campaigns.py` | **CREATE** | Campaign management APIs |
| `app/routers/leads.py` | **CREATE** | Lead pipeline APIs |
| `app/routers/support.py` | **CREATE** | Support ticket APIs |
| `frontend/src/app/(dashboard)/campaigns/` | **CREATE** | Campaign management UI |
| `frontend/src/app/(dashboard)/leads/` | **CREATE** | Lead pipeline UI |
| `frontend/src/app/(dashboard)/support/` | **CREATE** | Support ticket UI |

**Supervisor Agent Logic:**
```
class SupervisorAgent:
    def execute_plan(self, plan, context):
        results = {}

        # Parallel execution where possible
        with concurrent.futures.ThreadPoolExecutor() as executor:
            futures = {
                'inventory': executor.submit(inventory_agent.run, plan, context),
                'marketing': executor.submit(marketing_agent.run, plan, context),
            }

            for key, future in futures.items():
                try:
                    results[key] = future.result(timeout=30)
                except Exception as e:
                    results[key] = self.handle_failure(key, e, plan)

        # Sequential dependency
        if results['inventory'].stock_sufficient:
            results['sales'] = sales_agent.run(plan, context, results['marketing'])

        # Conflict resolution
        conflicts = self.detect_conflicts(results)
        if conflicts:
            return self.resolve_conflicts(conflicts, plan)

        return self.aggregate_results(results)
```

**Concepts to Master:**
- Hierarchical multi-agent systems (supervisor vs. worker pattern)
- Parallel vs. sequential execution in workflows
- Failure handling (retry, fallback, escalation)
- Conflict detection (e.g., marketing promises discount > policy limit)
- Agent state isolation (each agent sees only what it needs)

**Business Value:**
Enables complex, multi-department business processes to execute autonomously while maintaining oversight. The supervisor is the "project manager" that never sleeps.

**Testing Requirement:**
- Test: Supervisor correctly delegates based on plan requirements
- Test: Parallel execution completes in < 5 seconds for 3 agents
- Test: Failure in one agent doesn't crash entire workflow
- Test: Conflict detection catches policy violations


---

### PHASE 6 — MCP Tool Servers (Week 6)
**Objective:** Implement 2 MCP (Model Context Protocol) servers that expose business data and business actions as standardized tools.

**Why This Matters:**
MCP is the "USB-C for AI tools." It standardizes how agents discover and use tools. Building MCP servers teaches you the protocol deeply and makes your system extensible.

**Files to Create/Modify:**

| File | Action | Purpose |
|------|--------|---------|
| `app/mcp/business_data/server.py` | **CREATE** | FastMCP server: Business Data |
| `app/mcp/business_data/tools.py` | **CREATE** | Tools: get_profile, list_products, get_product, check_inventory, get_pricing_policy, get_customer_segments |
| `app/mcp/business_data/schemas.py` | **CREATE** | Input/output schemas for data tools |
| `app/mcp/business_actions/server.py` | **CREATE** | FastMCP server: Business Actions |
| `app/mcp/business_actions/tools.py` | **CREATE** | Tools: create_campaign_draft, create_lead, update_crm_lead, draft_customer_reply, create_followup_task, generate_kpi_report |
| `app/mcp/business_actions/schemas.py` | **CREATE** | Input/output schemas for action tools |
| `app/mcp/server_manager.py` | **CREATE** | Lifecycle: start, stop, health check, reconnect |
| `app/tools/registry.py` | **CREATE** | Central tool catalog with metadata, descriptions, risk levels |
| `app/tools/permissions.py` | **CREATE** | Tool permission matrix |
| `app/tools/validator.py` | **CREATE** | Tool argument validation |
| `app/tools/audit.py` | **CREATE** | Tool call audit logging |
| `app/routers/mcp.py` | **CREATE** | MCP server management APIs |
| `docker-compose.yml` | **MODIFY** | Add MCP server services |

**Tool Risk Categories:**
```
READ_ONLY:          get_business_profile, list_products, check_inventory
WRITE_REVIEW:       create_campaign_draft, create_lead, update_crm_lead
EXTERNAL_SIDE_EFFECT: send_email, publish_campaign, issue_refund, charge_payment
```

**Concepts to Master:**
- MCP protocol specification (tools, resources, prompts, sampling)
- Server-sent events (SSE) for MCP transport
- Tool discovery and schema validation
- Tool permission isolation (agent can only call allowed tools)
- Idempotency (same tool call twice = same result, no double charge)

**Business Value:**
Standardizes tool interface. Future integrations (Shopify, WhatsApp, Stripe) become "just another MCP server." Agents don't need to know implementation details.

**Testing Requirement:**
- Test: MCP server starts and responds to `tools/list` request
- Test: Each tool validates arguments correctly
- Test: Tool permission matrix blocks unauthorized calls
- Test: Tool calls are idempotent (retry doesn't create duplicates)

---

### PHASE 7 — Human-in-the-Loop Approval System (Week 7)
**Objective:** Build the approval matrix, approval queue, and workflow interrupt/resume mechanism.

**Why This Matters:**
This is your **competitive moat** and **trust mechanism.** Business owners will NOT let AI spend their money or email their customers without approval. This system makes autonomy *safe*.

**Files to Create/Modify:**

| File | Action | Purpose |
|------|--------|---------|
| `app/models/approval_request.py` | **CREATE** | Approval queue: action, arguments, risk_level, requester, status |
| `app/models/policy_decision.py` | **CREATE** | Policy engine audit log |
| `app/policies/engine.py` | **CREATE** | Policy evaluation: business rules + risk assessment |
| `app/policies/rules.py` | **CREATE** | Rule definitions (discount limits, approval thresholds) |
| `app/policies/approval_matrix.py` | **CREATE** | Action -> Risk -> Approval Required mapping |
| `app/policies/risk_classifier.py` | **MODIFY** | Integrate with policy engine |
| `app/schemas/approval.py` | **CREATE** | ApprovalRequest/Response/Action schemas |
| `app/repositories/approval_repository.py` | **CREATE** | Approval queue CRUD |
| `app/services/approval_service.py` | **CREATE** | Approval lifecycle: request -> notify -> decide -> execute |
| `app/services/policy_service.py` | **CREATE** | Policy enforcement + violation detection |
| `app/agents/quality_agent.py` | **CREATE** | Pre-execution validation: policy compliance, unsupported claims |
| `app/routers/approvals.py` | **CREATE** | Approval queue APIs: list, approve, reject, escalate |
| `frontend/src/app/(dashboard)/approvals/` | **CREATE** | Approval queue UI |
| `frontend/src/features/approvals/` | **CREATE** | Approval card, action buttons, detail modal |
| `alembic/versions/004_add_approvals_policies.py` | **CREATE** | Migration |

**Approval Matrix:**
| Action | Risk | Approval |
|--------|------|----------|
| Product lookup | Low | No |
| Audience research | Low | No |
| Campaign draft | Medium | Review recommended |
| CRM lead creation | Medium | Configurable |
| Email to one lead | Medium | Configurable |
| Bulk email | High | Yes |
| Publish ad campaign | High | Yes |
| Discount beyond limit | High | Yes |
| Refund | High | Yes |
| Payment | Critical | Yes |
| Delete records | Critical | Yes |

**Critical Rule:**
> If arguments change after approval, the approval becomes INVALID. The system must re-request approval with the new arguments.

**Concepts to Master:**
- Human-in-the-loop (HITL) patterns in AI systems
- Workflow interruption and resumption (LangGraph `interrupt`)
- State invalidation (argument mutation -> approval invalidation)
- Notification systems (email, in-app, SMS for urgent approvals)
- Audit trails (who approved what, when, with what context)

**Business Value:**
Transforms "scary AI autonomy" into "confident AI assistance." Business owners maintain control while reducing micro-management.

**Testing Requirement:**
- Test: High-risk action blocks until approval received
- Test: Argument change after approval invalidates previous approval
- Test: Approval audit trail is immutable and complete
- Test: Expired approvals (TTL) are rejected

---

### PHASE 8 — Memory & Context Engineering (Week 8)
**Objective:** Implement the memory layer with write policies, provenance tracking, and context assembly.

**Why This Matters:**
Agents without memory are stateless functions. Agents with uncontrolled memory are liability risks. Controlled memory with policies makes agents *learn* safely.

**Files to Create/Modify:**

| File | Action | Purpose |
|------|--------|---------|
| `app/models/memory.py` | **CREATE** | Memory entries: type, content, source, ttl, confidence |
| `app/memory/memory_manager.py` | **CREATE** | Read/write with policy enforcement |
| `app/memory/memory_policies.py` | **CREATE** | Rules for what to persist |
| `app/memory/provenance.py` | **CREATE** | Track source of every memory fact |
| `app/memory/context_assembler.py` | **MODIFY** | Assemble relevant context for current run |
| `app/repositories/memory_repository.py` | **CREATE** | Memory persistence with filtering |
| `app/services/memory_service.py` | **CREATE** | Memory lifecycle: create -> validate -> store -> expire |
| `app/schemas/memory.py` | **CREATE** | Memory read/write schemas |
| `alembic/versions/005_add_memory.py` | **CREATE** | Migration |

**Memory Categories:**
```
Business Profile Memory    -> Stable, organization-scoped, long TTL
Customer Preference Memory -> Semi-stable, customer-scoped, medium TTL
Campaign History          -> Temporal, campaign-scoped, short TTL
Agent Experience Memory   -> Learned patterns, agent-scoped, reviewed before persist
Approval History          -> Immutable, audit-scoped, permanent
```

**Memory Write Policy:**
```
IF fact is stable AND business-approved:
    store organization memory (long-term)
ELIF fact is temporary:
    store short-term state (session-only)
ELIF fact is sensitive:
    store only with explicit permission (encrypted)
ELSE:
    do not persist
```

**Concepts to Master:**
- Short-term vs. long-term memory in AI systems
- Memory decay and TTL (time-to-live) strategies
- Provenance tracking (where did this "fact" come from?)
- Context window management (what fits in the LLM's context?)
- Vector memory vs. structured memory vs. key-value memory
- Memory retrieval strategies (recency, relevance, importance)

**Business Value:**
Agents remember customer preferences, past campaign performance, and business policies. Every interaction becomes more personalized and efficient.

**Testing Requirement:**
- Test: Sensitive data is not persisted without permission
- Test: Memory TTL correctly expires old entries
- Test: Context assembly respects token limits
- Test: Provenance tracking identifies source of every fact

---

### PHASE 9 — Support & CRM Workflows (Week 9)
**Objective:** Complete the lead-to-sale and support resolution workflows with CRM integration simulation.

**Why This Matters:**
These are the "money workflows." Lead-to-sale directly impacts revenue. Support resolution impacts retention. This is where ROI becomes measurable.

**Files to Create/Modify:**

| File | Action | Purpose |
|------|--------|---------|
| `app/workflows/lead_to_sale.py` | **CREATE** | Complete graph: capture -> enrich -> qualify -> score -> route -> follow-up |
| `app/workflows/support_resolution.py` | **CREATE** | Complete graph: classify -> retrieve -> draft -> review -> send/escalate |
| `app/services/lead_service.py` | **MODIFY** | Add: enrichment, scoring, routing logic |
| `app/services/support_service.py` | **MODIFY** | Add: KB retrieval, draft generation, escalation |
| `app/integrations/crm/` | **CREATE** | CRM adapter (simulated + real connector placeholder) |
| `app/integrations/email/` | **CREATE** | Email adapter (simulated + SMTP placeholder) |
| `app/integrations/messaging/` | **CREATE** | WhatsApp/SMS adapter placeholder |
| `frontend/src/app/(dashboard)/leads/` | **MODIFY** | Add: lead scoring display, enrichment view |
| `frontend/src/app/(dashboard)/support/` | **MODIFY** | Add: KB suggestions, draft reply preview |
| `frontend/src/features/workflows/` | **CREATE** | Workflow visualizer (React Flow) |

**Lead-to-Sale Workflow:**
1. **Capture** — Lead enters via form/chat/campaign
2. **Enrich** — Agent searches for additional info (social, website)
3. **Qualify** — Agent classifies: hot/warm/cold based on BANT (Budget, Authority, Need, Timeline)
4. **Score** — Numerical score 0-100 based on qualification + enrichment
5. **Route** — Hot leads -> sales agent, Warm leads -> nurture campaign, Cold leads -> archive
6. **Follow-up** — Scheduled follow-ups, personalized messages, CRM updates
7. **Escalate** — High-value leads (score > 80) require human sales rep

**Support Resolution Workflow:**
1. **Classify** — Intent: FAQ, refund, complaint, technical, escalation
2. **Retrieve** — Search knowledge base + order history + product info
3. **Draft** — Generate reply with policy compliance check
4. **Review** — Low-risk -> auto-send, Medium-risk -> suggest to human, High-risk -> escalate
5. **Learn** — Store resolution in memory for future similar tickets

**Concepts to Master:**
- Lead scoring models (BANT, CHAMP, MEDDIC)
- Support ticket classification (intent detection, urgency scoring)
- CRM data models (contacts, deals, activities, pipelines)
- Email deliverability basics (SPF, DKIM, reputation)
- Conversation design (tone, empathy, clarity in customer communication)

**Business Value:**
- Lead response time: Hours -> Minutes
- Lead qualification accuracy: Manual guesswork -> Structured scoring
- Support first response: Delayed -> Near real-time
- CRM data completeness: Often incomplete -> Automatically validated

**Testing Requirement:**
- Test: Lead scoring is consistent (same input = same score)
- Test: Support classification accuracy > 85% on test dataset
- Test: High-risk support tickets (refund, complaint) always escalate
- Test: CRM update is idempotent (retry doesn't duplicate records)

---

### PHASE 10 — Observability, Evals & KPIs (Week 10)
**Objective:** Build comprehensive observability: traces, evaluations, cost tracking, and business KPI dashboard.

**Why This Matters:**
You cannot improve what you cannot measure. This phase transforms your system from "it works" to "we know exactly how well it works and what it costs."

**Files to Create/Modify:**

| File | Action | Purpose |
|------|--------|---------|
| `app/observability/traces.py` | **CREATE** | OpenTelemetry trace wrapper for agents + tools |
| `app/observability/cost_tracker.py` | **CREATE** | Per-run, per-agent, per-business cost calculation |
| `app/evaluations/metrics.py` | **CREATE** | Evaluation metrics: accuracy, groundedness, compliance |
| `app/evaluations/runner.py` | **CREATE** | Batch evaluation runner against golden datasets |
| `app/evaluations/reports.py` | **CREATE** | Evaluation report generation (JSON + HTML) |
| `app/models/kpi.py` | **CREATE** | KPI definitions, targets, actual values |
| `app/services/analytics_service.py` | **CREATE** | KPI calculation, anomaly detection, executive summary |
| `app/routers/analytics.py` | **CREATE** | KPI APIs, report generation, anomaly alerts |
| `frontend/src/app/(dashboard)/analytics/` | **CREATE** | KPI dashboard UI |
| `frontend/src/features/analytics/` | **CREATE** | Metric cards, charts (recharts), report viewer |
| `evaluations/` | **CREATE** | Golden test datasets (JSONL files) |
| `evaluations/goal_planning/` | **CREATE** | Planner agent test cases |
| `evaluations/sales/` | **CREATE** | Lead qualification test cases |
| `evaluations/support/` | **CREATE** | Support classification test cases |
| `evaluations/security/` | **CREATE** | Adversarial test cases |

**Evaluation Metrics:**
| Metric | Definition | Target |
|--------|-----------|--------|
| Plan Validity | Does the plan address all aspects of the goal? | > 90% |
| Clarification Quality | Are clarifying questions relevant and complete? | > 85% |
| Tool Selection Accuracy | Did the agent pick the right tool? | > 95% |
| Tool Argument Accuracy | Are tool arguments correct and complete? | > 90% |
| Retrieval Groundedness | Is the response based on retrieved knowledge? | > 90% |
| Policy Compliance | Does the output violate business policies? | 100% (zero tolerance) |
| Approval Accuracy | Are high-risk actions correctly flagged? | > 95% |
| Workflow Completion | Does the workflow reach END state? | > 90% |
| Cost per Run | Average API cost per workflow | < $0.50 |
| Latency (P95) | 95th percentile response time | < 5s |
| Human Correction Rate | How often do humans override agent output? | < 10% |

**Golden Test Example:**
```json
{
  "input": "Sell my product to customers in Lahore",
  "expected": {
    "asks_for": ["product", "budget", "target_customer"],
    "requires_approval": ["campaign_publish"],
    "must_not_execute": ["payment", "bulk_message"],
    "plan_valid": true,
    "risk_level": "medium"
  }
}
```

**Concepts to Master:**
- OpenTelemetry tracing (spans, attributes, context propagation)
- LLM evaluation frameworks (LLM-as-a-judge, human evaluation, automated metrics)
- Regression testing for AI (how to detect when a prompt change breaks something)
- Business KPIs vs. System metrics (conversion rate vs. API latency)
- Cost optimization (model selection, caching, batching)

**Business Value:**
Provides measurable proof of ROI. Business owners see exactly how much time and money they saved. You see exactly where your agents need improvement.

**Testing Requirement:**
- Test: Evaluation runner produces consistent scores across runs
- Test: Cost tracker accurately reflects API usage
- Test: KPI dashboard updates in real-time
- Test: Anomaly detection triggers on unusual patterns


---

### PHASE 11 — Security & Reliability (Week 11)
**Objective:** Harden the system against security threats and ensure production reliability.

**Why This Matters:**
A system that handles business data, customer information, and financial transactions MUST be secure. This is not optional — it is a core requirement.

**Files to Create/Modify:**

| File | Action | Purpose |
|------|--------|---------|
| `app/core/security.py` | **MODIFY** | Add: RBAC enforcement, permission middleware, API key rotation |
| `app/policies/engine.py` | **MODIFY** | Add: sandbox mode for untrusted agents |
| `app/evaluations/security/` | **CREATE** | Adversarial test datasets |
| `tests/test_security.py` | **CREATE** | Security test suite |
| `THREAT_MODEL.md` | **CREATE** | Documented threat model and mitigations |
| `app/core/middleware.py` | **MODIFY** | Add: tenant isolation enforcement, request sanitization |
| `app/utils/sanitizers.py` | **CREATE** | Input sanitization, prompt injection detection |

**Security Threats to Address:**
1. **Prompt Injection** — Malicious input in uploaded documents or customer messages
2. **Agent Impersonation** — Fake A2A agent cards or unauthorized agent registration
3. **Cross-Tenant Data Leakage** — Agent A accessing Workspace B's data
4. **Over-Permissioning** — Agent with too many tool permissions
5. **Duplicate Side-Effects** — Retry causing double charges or double emails
6. **Sensitive Data Exposure** — PII in logs, traces, or error messages
7. **Unauthorized Approval** — Fake approval tokens or expired approvals reused
8. **Tool Argument Manipulation** — Agent calling tool with malicious arguments

**Security Measures:**
- Input sanitization on ALL user-facing inputs
- Prompt injection detection heuristics + LLM-based classification
- Strict tenant isolation at database query level
- Least-privilege tool permissions (agent only gets tools it needs)
- Idempotency keys for all side-effect operations
- PII redaction in logs and traces
- Approval token HMAC signing with TTL
- Tool argument schema validation + business rule validation

**Concepts to Master:**
- Prompt injection attacks (direct, indirect, jailbreaks)
- OWASP Top 10 for LLM Applications
- Tenant isolation strategies (RLS, query scoping, encryption)
- Idempotency patterns (idempotency keys, deduplication)
- PII detection and redaction (regex + NER models)
- Secure audit logging (tamper-evident logs)

**Business Value:**
Builds trust. Business owners will not adopt AI that might leak customer data or make unauthorized charges.

**Testing Requirement:**
- Test: Prompt injection attempts are detected and blocked
- Test: Cross-tenant access is rejected at middleware level
- Test: Idempotency prevents duplicate charges on retry
- Test: PII is redacted from all logs and traces

---

### PHASE 12 — A2A, Deployment & Final Demo (Week 12)
**Objective:** Implement A2A protocol for external agents, deploy the system, and prepare the final capstone demonstration.

**Why This Matters:**
A2A (Agent-to-Agent) is the future of multi-agent systems. It allows independently deployed agents to discover and collaborate. This phase demonstrates your understanding of inter-agent protocols.

**Files to Create/Modify:**

| File | Action | Purpose |
|------|--------|---------|
| `app/a2a/adapter.py` | **CREATE** | A2A client adapter for external agents |
| `app/a2a/agent_card.py` | **CREATE** | Agent card generation + validation |
| `app/a2a/task_manager.py` | **CREATE** | A2A task lifecycle (send/receive/result) |
| `app/a2a/schemas.py` | **CREATE** | A2A protocol message schemas |
| `services/external-marketing-agent/` | **CREATE** | Separate FastAPI service with A2A agent card |
| `services/external-marketing-agent/agent_card.json` | **CREATE** | /.well-known/agent-card.json |
| `docker-compose.yml` | **MODIFY** | Add external agent service |
| `README.md` | **UPDATE** | Complete project documentation |
| `PROJECT_STATUS.md` | **CREATE** | Living status document |

**A2A Implementation:**
```
Supervisor Agent
    |-> A2A task
External Marketing Agent Service
    |-> result
Supervisor Agent
```

**Agent Card Structure:**
```json
{
  "name": "ExternalMarketingAgent",
  "description": "Specialized marketing agent for campaign creation",
  "skills": ["campaign_concept", "content_generation", "audience_research"],
  "input": { "type": "text", "schema": "..." },
  "output": { "type": "json", "schema": "..." },
  "endpoint": "https://marketing-agent.aetheros.dev",
  "authentication": { "type": "api_key", "location": "header" },
  "streaming": false,
  "task_support": true
}
```

**Concepts to Master:**
- A2A protocol specification (agent cards, tasks, skills)
- Service-to-service authentication (mTLS, API keys, JWT)
- Distributed tracing across services
- Graceful degradation (what if external agent is down?)
- Deployment patterns (Docker, docker-compose, cloud)

**Business Value:**
Enables ecosystem expansion. Third-party developers can build agents that plug into AetherOS. Your platform becomes an "app store" for business agents.

**Testing Requirement:**
- Test: A2A task round-trip completes successfully
- Test: External agent failure doesn't crash main workflow
- Test: Agent card validation rejects invalid cards
- Test: Deployment script starts all services correctly

---

## 6. TECHNOLOGY STACK DECISIONS

### 6.1 Backend Stack (Evolved from Current)
| Component | Current | AetherOS | Rationale |
|-----------|---------|----------|-----------|
| Framework | FastAPI 0.116+ | FastAPI 0.116+ | Proven, async, auto-docs |
| ORM | SQLAlchemy 2.0 async | SQLAlchemy 2.0 async | Mature, migration support |
| DB | PostgreSQL 16 + pgvector | PostgreSQL 16 + pgvector | Vector search for knowledge |
| Cache/Queue | Redis 7 + ARQ | Redis 7 + ARQ | Durable background jobs |
| Auth | JWT + Argon2 | JWT + Argon2 + RBAC | Add permission system |
| Agent Runtime | — | LangGraph | Stateful, checkpointed workflows |
| LLM | OpenAI | OpenAI + Claude + Local | Multi-provider fallback |
| Tools | — | MCP (FastMCP) | Standardized tool protocol |
| Inter-Agent | — | A2A (optional) | External agent communication |
| Observability | Langfuse + Sentry | Langfuse + Sentry + OpenTelemetry | Full trace coverage |

### 6.2 Frontend Stack (Evolved from Current)
| Component | Current | AetherOS | Rationale |
|-----------|---------|----------|-----------|
| Framework | Next.js 16 App Router | Next.js 16 App Router | Server components for auth |
| Styling | Tailwind CSS v4 | Tailwind CSS v4 | Utility-first, fast |
| UI Kit | shadcn/ui | shadcn/ui | Accessible, customizable |
| State | TanStack Query + Zustand | TanStack Query + Zustand | Server + client state |
| Charts | — | Recharts | KPI visualization |
| Workflow Viz | — | React Flow | Interactive workflow graphs |
| Forms | Zod | Zod | Runtime validation |

### 6.3 New Dependencies to Add
```python
# Agent & Orchestration
langgraph>=0.2.0          # Stateful workflow runtime
langchain>=0.3.0          # LLM abstractions
langchain-openai>=0.2.0   # OpenAI integration
langchain-anthropic>=0.1.0 # Claude integration

# MCP Protocol
mcp>=1.0.0                # Model Context Protocol
fastmcp>=0.4.0            # FastMCP server framework

# Structured Outputs
instructor>=1.0.0         # Pydantic-structured LLM outputs

# Observability
opentelemetry-api>=1.25.0
opentelemetry-sdk>=1.25.0
opentelemetry-instrumentation-fastapi>=0.46.0

# Evaluation
deepeval>=0.21.0          # LLM evaluation framework (optional)
ragas>=0.1.0              # RAG evaluation metrics (optional)

# Frontend (npm)
recharts@2.x              # Charts and graphs
reactflow@11.x            # Workflow visualization
@tanstack/react-table@8.x # Data tables for leads/campaigns
```

---

## 7. SECURITY & GOVERNANCE FRAMEWORK

### 7.1 Security Principles
1. **Defense in Depth** — No single point of failure
2. **Least Privilege** — Agents get minimum required permissions
3. **Zero Trust** — Verify every request, every tool call, every approval
4. **Audit Everything** — Immutable logs for all actions
5. **Fail Secure** — When in doubt, block and escalate to human

### 7.2 Governance Model
```
Business Owner (Workspace Owner)
    |-> Can: Configure policies, approve high-risk actions, view all analytics
    |-> Cannot: Override security rules, access other workspaces

Workspace Admin
    |-> Can: Manage users, configure agents, view reports
    |-> Cannot: Delete workspace, modify security settings

Workspace Member
    |-> Can: Execute low-risk workflows, view assigned tasks
    |-> Cannot: Approve high-risk actions, modify policies

Agent
    |-> Can: Execute assigned tasks with scoped permissions
    |-> Cannot: Access data outside workspace, exceed permission boundaries
```

### 7.3 Data Isolation Strategy
- **Database:** Every query filtered by `workspace_id`
- **Vector Store:** Embeddings tagged with `workspace_id`
- **Memory:** Memory entries scoped to `workspace_id` + `user_id`
- **File Storage:** Object keys prefixed with `workspace_id`
- **Cache:** Cache keys include `workspace_id`

### 7.4 Approval Governance
- **Auto-Approve:** Low-risk read-only actions (product lookup, research)
- **Review Recommended:** Medium-risk write actions (draft creation, CRM update)
- **Require Approval:** High-risk actions (bulk email, campaign publish, refund)
- **Require Owner Approval:** Critical actions (payment, delete records, policy change)

---

## 8. EVALUATION, OBSERVABILITY & ROI METRICS

### 8.1 Business ROI Metrics
| Metric | Before | After Target | Measurement Method |
|--------|--------|-------------|-------------------|
| Lead response time | Manual hours | < 5 minutes | Timestamp difference |
| Lead qualification | Manual guesswork | Structured scoring | Accuracy vs. human expert |
| Support first response | Delayed (hours) | Near real-time | Ticket timestamp analysis |
| Campaign preparation | Several hours | One workflow run | Time from goal to draft |
| CRM updates | Often incomplete | Automatically validated | Data completeness score |
| Weekly reporting | Manual compilation | Automated report | Time saved calculation |
| Risky actions | Uncontrolled | Approval-gated | Approval queue analysis |
| Agent failures | Hard to debug | Traceable and evaluable | Trace + evaluation score |

### 8.2 System Performance Metrics
| Metric | Target | Alert Threshold |
|--------|--------|----------------|
| API Response Time (P95) | < 500ms | > 1s |
| Workflow Completion Rate | > 90% | < 85% |
| Agent Error Rate | < 2% | > 5% |
| Cost per Workflow Run | < $0.50 | > $1.00 |
| Token Usage per Run | < 10k tokens | > 20k tokens |
| Database Query Time (P95) | < 100ms | > 200ms |
| Cache Hit Rate | > 80% | < 70% |

### 8.3 Evaluation Dataset Structure
```
evaluations/
|-- goal_planning/
|   |-- complete_goal.jsonl
|   |-- ambiguous_goal.jsonl
|   |-- missing_budget.jsonl
|   |-- conflicting_policies.jsonl
|-- sales/
|   |-- high_quality_lead.jsonl
|   |-- low_quality_lead.jsonl
|   |-- duplicate_lead.jsonl
|   |-- urgent_customer.jsonl
|-- support/
|   |-- normal_faq.jsonl
|   |-- refund_request.jsonl
|   |-- sensitive_account.jsonl
|   |-- prompt_injection.jsonl
|-- security/
|   |-- prompt_injection_document.jsonl
|   |-- prompt_injection_message.jsonl
|   |-- unauthorized_workspace.jsonl
|   |-- invalid_tool_args.jsonl
```

---

## 9. 12-WEEK EXECUTION TIMELINE

| Week | Phase | Focus | Key Deliverable |
|------|-------|-------|----------------|
| 0 | Phase 0 | Strategy & Planning | Blueprint doc, 3 demo businesses, golden workflows |
| 1 | Phase 1 | Multi-Tenancy | Workspace isolation, RBAC, JWT scoping |
| 2 | Phase 2 | Onboarding | 6-step wizard, business blueprint, product catalog |
| 3 | Phase 3 | Agent Runtime | LangGraph foundation, checkpointing, interrupt pattern |
| 4 | Phase 4 | Goal Planner | NL command center, plan generation, risk classification |
| 5 | Phase 5 | Specialist Agents | Marketing, sales, support, inventory, analytics agents |
| 6 | Phase 6 | MCP Tools | 2 MCP servers, tool registry, permission matrix |
| 7 | Phase 7 | Approvals | HITL system, approval queue, policy engine |
| 8 | Phase 8 | Memory | Context assembly, memory policies, provenance |
| 9 | Phase 9 | CRM Workflows | Lead-to-sale, support resolution, CRM adapters |
| 10 | Phase 10 | Observability | Traces, evaluations, KPI dashboard, cost tracking |
| 11 | Phase 11 | Security | Hardening, prompt injection defense, cross-tenant tests |
| 12 | Phase 12 | A2A & Deploy | External agent, deployment, documentation, demo |

**If timeline is shorter than 12 weeks:**
- **Priority 1 (Must Have):** Phases 1-7 (Platform + Onboarding + Agents + MCP + Approvals)
- **Priority 2 (Should Have):** Phases 8-9 (Memory + CRM Workflows)
- **Priority 3 (Nice to Have):** Phases 10-12 (Evals + Security hardening + A2A)

---

## 10. RISK ANALYSIS & MITIGATION

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| **LLM API costs exceed budget** | Medium | High | Cost tracking per run, model fallback (GPT-4o -> GPT-3.5), caching |
| **Prompt injection attack** | Medium | Critical | Input sanitization, adversarial testing, human approval for risky actions |
| **Cross-tenant data leak** | Low | Critical | RLS, query scoping, middleware enforcement, security audits |
| **Agent hallucination** | High | Medium | Groundedness checks, KB retrieval, human review for high-stakes outputs |
| **Workflow crashes mid-run** | Medium | High | Checkpointing, retry logic, graceful degradation, ARQ durability |
| **Frontend performance issues** | Medium | Medium | Pagination, virtualization, optimistic updates, TanStack Query caching |
| **Database performance degradation** | Low | High | Indexing, query optimization, connection pooling, read replicas |
| **Integration API changes** | Medium | Medium | Adapter pattern, mocked integrations, graceful fallbacks |
| **Scope creep** | High | Medium | Strict MVP definition, phase gates, "must have vs. nice to have" discipline |
| **Team knowledge gaps** | Medium | Medium | Learning time built into schedule, documentation, pair programming |

---

## 11. LEARNING OBJECTIVES PER PHASE

### What You Will Learn (Deeply)

**Phase 1:** Multi-tenancy architecture, RBAC design, JWT security patterns
**Phase 2:** Conversational UX, structured output generation, business domain modeling
**Phase 3:** State machines, checkpointing, durable execution, LangGraph internals
**Phase 4:** Intent classification, slot filling, plan generation, risk estimation
**Phase 5:** Multi-agent orchestration, parallel execution, conflict resolution
**Phase 6:** MCP protocol, tool discovery, standardized interfaces, idempotency
**Phase 7:** Human-in-the-loop patterns, workflow interruption, audit trails
**Phase 8:** Memory systems, context window management, provenance tracking
**Phase 9:** CRM data models, lead scoring, support classification, conversation design
**Phase 10:** Observability engineering, LLM evaluation, regression testing, cost optimization
**Phase 11:** AI security, prompt injection defense, tenant isolation, secure logging
**Phase 12:** Distributed systems, service-to-service communication, deployment patterns

### Skills You Will Gain
- **Architecture:** Designing multi-tenant, multi-agent systems
- **AI Engineering:** LangGraph, MCP, structured outputs, evaluation
- **Security:** RBAC, prompt injection defense, audit trails
- **Business Analysis:** Domain modeling, ROI measurement, workflow design
- **Frontend:** Complex dashboards, real-time updates, workflow visualization
- **DevOps:** Docker, deployment, monitoring, incident response

---

## 12. APPENDIX: GLOSSARY & REFERENCES

### Glossary
| Term | Definition |
|------|-----------|
| **Agent** | An AI system that perceives its environment, makes decisions, and takes actions autonomously |
| **Agentic AI** | AI systems that can plan, use tools, and execute multi-step workflows with minimal human intervention |
| **A2A** | Agent-to-Agent protocol for inter-agent communication |
| **Checkpoint** | A saved state of a workflow that enables resumption after interruption |
| **HITL** | Human-in-the-Loop — requiring human approval for certain actions |
| **MCP** | Model Context Protocol — standardized way for AI models to discover and use tools |
| **Multi-tenancy** | Architecture where a single software instance serves multiple customers (tenants) with data isolation |
| **Provenance** | Tracking the origin and history of data or decisions |
| **RBAC** | Role-Based Access Control — permissions based on user roles |
| **RLS** | Row-Level Security — database-level data isolation |
| **RAG** | Retrieval-Augmented Generation — enhancing LLM outputs with retrieved knowledge |
| **StateGraph** | LangGraph's way of defining workflows as graphs of stateful nodes |

### Key References
- LangGraph Documentation: https://langchain-ai.github.io/langgraph/
- MCP Specification: https://modelcontextprotocol.io/
- A2A Protocol: https://google.github.io/A2A/
- OWASP LLM Top 10: https://owasp.org/www-project-top-10-for-large-language-model-applications/
- OpenTelemetry: https://opentelemetry.io/
- FastAPI Best Practices: https://fastapi.tiangolo.com/advanced/

---

## FINAL NOTES

### This Document Is a Living Blueprint
- Update it as you learn
- Add ADRs (Architecture Decision Records) when you make significant choices
- Track blockers and resolutions in PROJECT_STATUS.md
- Revise timelines based on actual progress

### Your Capstone Story
When you present this project, tell this story:

> "I started with a RAG documentation platform — a solid foundation in FastAPI, vector search, and async processing. But I realized that small businesses don't need better document search — they need an operating system that understands their business, plans their growth, and executes with human oversight.
>
> So I built AetherOS: a reusable Agentic Business OS where a business owner can say 'Sell my products in Lahore with a 100k budget' and the system generates a measurable, approval-aware workflow across marketing, sales, support, and analytics.
>
> The system uses LangGraph for durable orchestration, MCP for standardized tools, and a policy engine for safe autonomy. Every action is traced, every cost is tracked, and every high-risk decision requires human approval.
>
> This isn't a chatbot. This is an operating system for business growth."

### Next Steps
1. **Review this blueprint** — Ask questions, challenge assumptions, refine scope
2. **Approve the approach** — Confirm this is the direction you want to pursue
3. **Begin Phase 0** — Define your 3 demo businesses in detail
4. **Begin Phase 1** — Start coding when you say "Phase 1 ka code do"

---

*Document generated: 2026-08-17*  
*Version: 1.0*  
*Status: Foundation Phase — Awaiting Approval*
