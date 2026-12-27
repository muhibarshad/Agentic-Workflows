/** Hand-written response types for the AetherOS API (subset used by the UI). */

export type Page<T> = { items: T[]; total: number; limit: number; offset: number };

export type Product = {
  id: string;
  name: string;
  sku: string | null;
  category: string | null;
  price: string;
  cost: string;
  currency: string | null;
  stock_quantity: number;
  reorder_level: number;
  is_active: boolean;
  is_low_stock: boolean;
  margin_percent: string | number | null;
};

export type Lead = {
  id: string;
  full_name: string;
  email: string | null;
  company: string | null;
  source: string;
  message: string | null;
  status: string;
  qualification: string | null;
  score: number | null;
  score_breakdown: Record<string, number>;
  created_at: string;
};

export type Campaign = {
  id: string;
  name: string;
  objective: string | null;
  status: string;
  channels: string[];
  target_segment: string | null;
  target_location: string | null;
  budget: string;
  currency: string;
  discount_percent: string;
  content: Record<string, unknown>;
  created_by_agent: string | null;
  created_at: string;
};

export type Ticket = {
  id: string;
  customer_name: string;
  subject: string;
  message: string;
  intent: string | null;
  urgency: string | null;
  risk_level: string | null;
  status: string;
  draft_reply: string | null;
  final_reply: string | null;
  resolution_route: string | null;
  injection_flagged: boolean;
  created_at: string;
};

export type PlanStep = {
  id: string;
  name: string;
  agent: string;
  tool: string | null;
  description: string;
  risk_level: string;
  requires_approval: boolean;
  depends_on: string[];
};

export type Plan = {
  intent: string;
  summary?: string;
  steps: PlanStep[];
  required_tools: string[];
  requires_approval: string[];
  must_not_execute: string[];
  clarifying_questions: { slot: string; question: string; blocking?: boolean }[];
  risk_level: string;
  residual_risk?: string;
  estimated_cost?: Record<string, number>;
  kpis?: string[];
  plan_valid: boolean;
};

export type Goal = {
  id: string;
  natural_language: string;
  intent: string;
  slots: Record<string, unknown>;
  clarifying_questions: Plan["clarifying_questions"];
  plan: Plan;
  risk_level: string;
  estimated_cost_usd: number;
  status: string;
  workflow_run_id: string | null;
  created_at: string;
};

export type WorkflowRun = {
  id: string;
  workflow_name: string;
  workflow_version: string;
  status: string;
  input: Record<string, unknown>;
  current_node: string | null;
  next_node: string | null;
  interrupt: Record<string, unknown> | null;
  error: string | null;
  steps_executed: number;
  goal_id: string | null;
  duration_ms: number | null;
  created_at: string;
  updated_at: string;
  report: Record<string, unknown> | null;
  trace: { node: string; status?: string; duration_ms?: number }[];
};

export type WorkflowRunDetail = WorkflowRun & { state: Record<string, unknown> };

export type Checkpoint = {
  sequence: number;
  node: string;
  next_node: string | null;
  status: string;
  created_at: string;
};

export type WorkflowDefinition = {
  name: string;
  version: string;
  description: string;
  input_schema: Record<string, unknown>;
  graph: {
    entry: string;
    nodes: string[];
    edges: { from: string; to: string; condition?: string }[];
  };
};

export type Approval = {
  id: string;
  action: string;
  arguments: Record<string, unknown>;
  risk_level: string;
  arguments_hash: string;
  reason: string | null;
  requested_by: string;
  status: string;
  workflow_run_id: string | null;
  expires_at: string;
  decided_at: string | null;
  decision_note: string | null;
  created_at: string;
};

export type OnboardingStatus = {
  current_step: number;
  completed: boolean;
  steps: Record<string, boolean>;
  missing_information: string[];
};

export type Blueprint = {
  business_profile: Record<string, string | null>;
  departments_enabled: string[];
  recommended_agents: string[];
  recommended_workflows: string[];
  required_integrations: string[];
  kpis: string[];
  missing_information: string[];
  readiness_score: number;
};
