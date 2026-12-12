"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Sparkles } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorNote, Loading, NativeSelect, PageHeader, Textarea } from "@/components/aos/ui";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { get, post, put } from "@/lib/aos/client";
import type { Blueprint, OnboardingStatus } from "@/lib/aos/types";
import { cn } from "@/lib/utils";

const STEPS = [
  { key: "identity", title: "Business identity" },
  { key: "products", title: "Products & services" },
  { key: "customers", title: "Customers" },
  { key: "policies", title: "Policies" },
  { key: "integrations", title: "Integrations" },
  { key: "goals", title: "Goals" },
] as const;

type StepKey = (typeof STEPS)[number]["key"];

const lines = (v: FormDataEntryValue | null) =>
  String(v ?? "")
    .split(/\n|,/)
    .map((s) => s.trim())
    .filter(Boolean);
const num = (v: FormDataEntryValue | null) => (v === null || v === "" ? null : Number(v));

/** Turn each step's form into the API payload. */
function payload(step: StepKey, f: FormData): unknown {
  switch (step) {
    case "identity":
      return {
        business_name: f.get("business_name"),
        industry: f.get("industry"),
        business_model: f.get("business_model"),
        city: f.get("city") || null,
        country: f.get("country") || null,
        currency: String(f.get("currency") || "PKR").toUpperCase(),
        description: f.get("description") || null,
      };
    case "products":
      // one product per line: Name | price | cost | stock
      return {
        products: lines(f.get("products")).map((row) => {
          const [name, price = "0", cost = "0", stock = "0"] = row.split("|").map((x) => x.trim());
          return { name, price, cost, stock_quantity: Number(stock) || 0 };
        }),
      };
    case "customers":
      return {
        target_market: f.get("target_market") || null,
        geography: lines(f.get("geography")),
        languages: lines(f.get("languages")),
        segments: lines(f.get("segments")).map((name) => ({ name })),
      };
    case "policies":
      return {
        refund_policy: f.get("refund_policy") || null,
        max_discount_percent: num(f.get("max_discount_percent")) ?? 20,
        campaign_budget_approval_threshold: num(f.get("threshold")) ?? 50000,
        communication_tone: f.get("tone") || "friendly",
        require_approval_for_single_email: f.get("approve_email") === "on",
        auto_send_support_replies: f.get("auto_reply") === "on",
      };
    case "integrations":
      return {
        email: { provider: "simulated", enabled: f.get("email") === "on" },
        crm: { provider: "builtin", enabled: f.get("crm") === "on" },
        messaging: { provider: "simulated", enabled: f.get("messaging") === "on" },
      };
    case "goals":
      return {
        monthly_revenue_target: num(f.get("revenue")),
        monthly_lead_target: num(f.get("leads")),
        monthly_marketing_budget: num(f.get("budget")),
        priorities: lines(f.get("priorities")),
      };
  }
}

export function OnboardingView() {
  const qc = useQueryClient();
  const status = useQuery({ queryKey: ["onboarding"], queryFn: () => get<OnboardingStatus>("api/onboarding/status") });
  const [active, setActive] = useState<StepKey>("identity");
  const save = useMutation({
    mutationFn: ({ step, body }: { step: StepKey; body: unknown }) => put<OnboardingStatus>(`api/onboarding/${step}`, body),
    onSuccess: (s, { step }) => {
      qc.setQueryData(["onboarding"], s);
      toast.success("Saved");
      const idx = STEPS.findIndex((x) => x.key === step);
      if (idx < STEPS.length - 1) setActive(STEPS[idx + 1].key);
    },
  });
  const blueprint = useMutation({ mutationFn: () => post<Blueprint>("api/onboarding/blueprint") });

  function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    save.mutate({ step: active, body: payload(active, new FormData(event.currentTarget)) });
  }

  if (status.isLoading) return <Loading />;
  if (status.error) return <ErrorNote error={status.error} />;
  const s = status.data!;

  return (
    <div>
      <PageHeader
        title="Set up your business"
        description="Six short steps. Everything stays editable, and agents only use what you approve here."
        actions={
          <Button onClick={() => blueprint.mutate()} disabled={blueprint.isPending}>
            <Sparkles className="size-4" /> {blueprint.isPending ? "Generating…" : "Generate blueprint"}
          </Button>
        }
      />
      <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
        <ol className="space-y-1">
          {STEPS.map((step, i) => (
            <li key={step.key}>
              <button
                type="button"
                onClick={() => setActive(step.key)}
                className={cn(
                  "flex w-full items-center gap-2 rounded-md px-3 py-2 text-left text-sm",
                  active === step.key ? "bg-accent font-medium" : "hover:bg-accent/50",
                )}
              >
                <span
                  className={cn(
                    "flex size-5 items-center justify-center rounded-full border text-xs",
                    s.steps[step.key] && "border-emerald-500 bg-emerald-500 text-white",
                  )}
                >
                  {s.steps[step.key] ? <Check className="size-3" /> : i + 1}
                </span>
                {step.title}
              </button>
            </li>
          ))}
          {s.missing_information.length > 0 && (
            <li className="mt-4 rounded-md bg-muted p-3 text-xs text-muted-foreground">
              Still missing: {s.missing_information.join(", ")}
            </li>
          )}
        </ol>

        <Card>
          <CardHeader>
            <CardTitle>{STEPS.find((x) => x.key === active)?.title}</CardTitle>
          </CardHeader>
          <CardContent>
            <form key={active} onSubmit={onSubmit} className="grid gap-4">
              <StepFields step={active} />
              <div className="flex items-center gap-3">
                <Button type="submit" disabled={save.isPending}>{save.isPending ? "Saving…" : "Save & continue"}</Button>
                {save.error && <span className="text-sm text-destructive">{save.error.message}</span>}
              </div>
            </form>
          </CardContent>
        </Card>
      </div>

      {blueprint.error && <div className="mt-6"><ErrorNote error={blueprint.error} /></div>}
      {blueprint.data && <BlueprintCard bp={blueprint.data} />}
    </div>
  );
}

function Field({ id, label, children }: { id: string; label: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children}
    </div>
  );
}

function StepFields({ step }: { step: StepKey }) {
  switch (step) {
    case "identity":
      return (
        <div className="grid gap-4 md:grid-cols-2">
          <Field id="business_name" label="Business name"><Input id="business_name" name="business_name" required minLength={2} /></Field>
          <Field id="industry" label="Industry">
            <NativeSelect id="industry" name="industry" defaultValue="ecommerce">
              {["ecommerce", "retail", "services", "food_and_beverage", "healthcare", "manufacturing", "other"].map((v) => (
                <option key={v} value={v}>{v.replaceAll("_", " ")}</option>
              ))}
            </NativeSelect>
          </Field>
          <Field id="business_model" label="Business model">
            <NativeSelect id="business_model" name="business_model" defaultValue="d2c">
              {["d2c", "b2b", "wholesale", "service", "hybrid"].map((v) => <option key={v} value={v}>{v}</option>)}
            </NativeSelect>
          </Field>
          <Field id="currency" label="Currency"><Input id="currency" name="currency" defaultValue="PKR" maxLength={3} /></Field>
          <Field id="city" label="City"><Input id="city" name="city" /></Field>
          <Field id="country" label="Country"><Input id="country" name="country" /></Field>
          <div className="md:col-span-2">
            <Field id="description" label="What do you sell?"><Textarea id="description" name="description" /></Field>
          </div>
        </div>
      );
    case "products":
      return (
        <Field id="products" label="One product per line — Name | price | cost | stock">
          <Textarea id="products" name="products" className="min-h-40 font-mono text-xs" placeholder={"Vitamin C Serum | 2800 | 950 | 240\nSunscreen SPF 50 | 1800 | 700 | 60"} required />
        </Field>
      );
    case "customers":
      return (
        <div className="grid gap-4">
          <Field id="target_market" label="Target market"><Input id="target_market" name="target_market" placeholder="Women 18-35 who care about skincare" /></Field>
          <Field id="geography" label="Cities / regions (comma separated)"><Input id="geography" name="geography" placeholder="Lahore, Karachi" /></Field>
          <Field id="languages" label="Languages"><Input id="languages" name="languages" placeholder="English, Urdu" /></Field>
          <Field id="segments" label="Customer segments (one per line)"><Textarea id="segments" name="segments" placeholder={"Young Professionals\nUniversity Students"} /></Field>
        </div>
      );
    case "policies":
      return (
        <div className="grid gap-4 md:grid-cols-2">
          <div className="md:col-span-2"><Field id="refund_policy" label="Refund policy"><Textarea id="refund_policy" name="refund_policy" placeholder="Unopened items can be returned within 7 days." /></Field></div>
          <Field id="max_discount_percent" label="Max discount without approval (%)"><Input id="max_discount_percent" name="max_discount_percent" type="number" min={0} max={100} defaultValue={20} /></Field>
          <Field id="threshold" label="Campaign budget that needs approval"><Input id="threshold" name="threshold" type="number" min={0} defaultValue={50000} /></Field>
          <Field id="tone" label="Brand tone"><Input id="tone" name="tone" defaultValue="friendly" /></Field>
          <div className="grid gap-2 text-sm">
            <label className="flex items-center gap-2"><input type="checkbox" name="approve_email" /> Approve every single email</label>
            <label className="flex items-center gap-2"><input type="checkbox" name="auto_reply" defaultChecked /> Auto-send low-risk support replies</label>
          </div>
        </div>
      );
    case "integrations":
      return (
        <div className="grid gap-2 text-sm">
          <p className="text-muted-foreground">Integrations run in safe simulated mode until real credentials are connected.</p>
          <label className="flex items-center gap-2"><input type="checkbox" name="email" defaultChecked /> Email (simulated outbox)</label>
          <label className="flex items-center gap-2"><input type="checkbox" name="crm" defaultChecked /> Built-in CRM</label>
          <label className="flex items-center gap-2"><input type="checkbox" name="messaging" /> WhatsApp / SMS (simulated)</label>
        </div>
      );
    case "goals":
      return (
        <div className="grid gap-4 md:grid-cols-3">
          <Field id="revenue" label="Monthly revenue target"><Input id="revenue" name="revenue" type="number" min={0} /></Field>
          <Field id="leads" label="Monthly lead target"><Input id="leads" name="leads" type="number" min={0} /></Field>
          <Field id="budget" label="Monthly marketing budget"><Input id="budget" name="budget" type="number" min={0} /></Field>
          <div className="md:col-span-3"><Field id="priorities" label="Priorities (one per line)"><Textarea id="priorities" name="priorities" placeholder={"Grow online sales\nFaster support"} /></Field></div>
        </div>
      );
  }
}

function BlueprintCard({ bp }: { bp: Blueprint }) {
  const sections: [string, string[]][] = [
    ["Departments", bp.departments_enabled],
    ["Recommended agents", bp.recommended_agents],
    ["Recommended workflows", bp.recommended_workflows],
    ["KPIs to track", bp.kpis],
    ["Integrations needed", bp.required_integrations],
    ["Missing information", bp.missing_information],
  ];
  return (
    <Card className="mt-6">
      <CardHeader>
        <CardTitle>Business blueprint · readiness {bp.readiness_score}%</CardTitle>
        <CardDescription>
          {[bp.business_profile.name, bp.business_profile.industry, bp.business_profile.location].filter(Boolean).join(" · ")}
        </CardDescription>
        <div className="mt-2 h-2 rounded-full bg-muted">
          <div className="h-2 rounded-full bg-primary" style={{ width: `${bp.readiness_score}%` }} />
        </div>
      </CardHeader>
      <CardContent className="grid gap-4 md:grid-cols-3">
        {sections.map(([title, items]) => (
          <div key={title}>
            <p className="mb-1 text-sm font-medium">{title}</p>
            {items.length === 0 ? (
              <p className="text-xs text-muted-foreground">—</p>
            ) : (
              <ul className="space-y-0.5 text-sm text-muted-foreground">
                {items.map((x) => <li key={x}>{x.replaceAll("_", " ")}</li>)}
              </ul>
            )}
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
