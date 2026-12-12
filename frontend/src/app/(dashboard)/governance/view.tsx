"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldCheck, ShieldX } from "lucide-react";
import { useState } from "react";

import { ErrorNote, Loading, PageHeader, StatusBadge, Table, Td, Textarea, timeAgo } from "@/components/aos/ui";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { get, patch, post } from "@/lib/aos/client";

type AuditEvent = {
  sequence: number;
  event_type: string;
  actor_type: string;
  actor_id: string | null;
  resource_type: string | null;
  hash: string;
  created_at: string;
};
type Agent = { name: string; version: string; description: string; allowed_tools: string[]; enabled: boolean };
type Tool = { name: string; description: string; server: string; annotations?: Record<string, unknown> };
type ToolCall = { id: string; tool: string; agent: string; status: string; latency_ms: number | null; created_at: string };
type Verify = { valid: boolean; events_checked: number; broken_at_sequence: number | null };

const TABS = ["Audit", "Agents", "Tools", "Policy lab"] as const;

export function GovernanceView() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Audit");
  return (
    <div>
      <PageHeader
        title="Governance"
        description="Tamper-evident audit trail, agent permissions, MCP tool registry and a dry-run policy lab."
      />
      <div className="mb-6 flex gap-1 border-b">
        {TABS.map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={`-mb-px border-b-2 px-3 py-2 text-sm ${tab === t ? "border-primary font-medium" : "border-transparent text-muted-foreground hover:text-foreground"}`}
          >
            {t}
          </button>
        ))}
      </div>
      {tab === "Audit" && <AuditTab />}
      {tab === "Agents" && <AgentsTab />}
      {tab === "Tools" && <ToolsTab />}
      {tab === "Policy lab" && <PolicyLab />}
    </div>
  );
}

function AuditTab() {
  const events = useQuery({ queryKey: ["audit"], queryFn: () => get<AuditEvent[]>("api/governance/audit?limit=200") });
  const verify = useMutation({ mutationFn: () => get<Verify>("api/governance/audit/verify") });
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <Button variant="outline" onClick={() => verify.mutate()} disabled={verify.isPending}>
          Verify hash chain
        </Button>
        {verify.data && (
          <span className={`flex items-center gap-1 text-sm ${verify.data.valid ? "text-emerald-600" : "text-destructive"}`}>
            {verify.data.valid ? <ShieldCheck className="size-4" /> : <ShieldX className="size-4" />}
            {verify.data.valid
              ? `Intact — ${verify.data.events_checked} events verified`
              : `Tampering detected at event #${verify.data.broken_at_sequence}`}
          </span>
        )}
        {verify.error && <ErrorNote error={verify.error} />}
      </div>
      {events.isLoading && <Loading />}
      {events.error && <ErrorNote error={events.error} />}
      {events.data && (
        <Table head={["#", "Event", "Actor", "Resource", "Hash", "When"]}>
          {events.data.map((e) => (
            <tr key={e.sequence}>
              <Td>{e.sequence}</Td>
              <Td className="font-mono text-xs">{e.event_type}</Td>
              <Td>{e.actor_type}{e.actor_id ? `:${e.actor_id.slice(0, 12)}` : ""}</Td>
              <Td>{e.resource_type ?? "—"}</Td>
              <Td className="font-mono text-xs text-muted-foreground">{e.hash.slice(0, 12)}…</Td>
              <Td className="text-muted-foreground">{timeAgo(e.created_at)}</Td>
            </tr>
          ))}
        </Table>
      )}
    </div>
  );
}

function AgentsTab() {
  const qc = useQueryClient();
  const agents = useQuery({ queryKey: ["agents"], queryFn: () => get<Agent[]>("api/governance/agents") });
  const toggle = useMutation({
    mutationFn: ({ name, enabled }: { name: string; enabled: boolean }) => patch(`api/governance/agents/${name}`, { enabled }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["agents"] }),
  });
  if (agents.isLoading) return <Loading />;
  if (agents.error) return <ErrorNote error={agents.error} />;
  return (
    <div className="grid gap-4 md:grid-cols-2">
      {agents.data?.map((a) => (
        <Card key={a.name}>
          <CardHeader>
            <div className="flex items-center gap-2">
              <CardTitle className="flex-1 capitalize">{a.name} agent</CardTitle>
              <Switch
                checked={a.enabled}
                onCheckedChange={(enabled: boolean) => toggle.mutate({ name: a.name, enabled })}
                aria-label={`Enable ${a.name}`}
              />
            </div>
            <CardDescription>{a.description} · v{a.version}</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-1">
            {a.allowed_tools.length === 0 && <span className="text-xs text-muted-foreground">No tools (pure reasoning)</span>}
            {a.allowed_tools.map((t) => (
              <code key={t} className="rounded bg-muted px-1.5 py-0.5 text-xs">{t}</code>
            ))}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function ToolsTab() {
  const tools = useQuery({ queryKey: ["tools"], queryFn: () => get<Tool[]>("api/governance/tools") });
  const calls = useQuery({ queryKey: ["tool-calls"], queryFn: () => get<ToolCall[]>("api/governance/tool-calls?limit=50") });
  return (
    <div className="space-y-6">
      {tools.isLoading && <Loading />}
      {tools.data && (
        <Table head={["Tool", "MCP server", "Description", "Hints"]}>
          {tools.data.map((t) => (
            <tr key={t.name}>
              <Td className="font-mono text-xs">{t.name}</Td>
              <Td>{t.server.replaceAll("_", " ")}</Td>
              <Td className="text-muted-foreground">{t.description}</Td>
              <Td className="text-xs">
                {Object.entries(t.annotations ?? {})
                  .filter(([, v]) => v === true)
                  .map(([k]) => k.replace("Hint", ""))
                  .join(", ") || "—"}
              </Td>
            </tr>
          ))}
        </Table>
      )}
      <h3 className="font-semibold">Recent tool calls</h3>
      {calls.data && (
        <Table head={["Tool", "Agent", "Status", "Latency", "When"]}>
          {calls.data.map((c) => (
            <tr key={c.id}>
              <Td className="font-mono text-xs">{c.tool}</Td>
              <Td>{c.agent}</Td>
              <Td><StatusBadge value={c.status} /></Td>
              <Td>{c.latency_ms != null ? `${c.latency_ms} ms` : "—"}</Td>
              <Td className="text-muted-foreground">{timeAgo(c.created_at)}</Td>
            </tr>
          ))}
        </Table>
      )}
    </div>
  );
}

function PolicyLab() {
  const [action, setAction] = useState("create_campaign_draft");
  const [args, setArgs] = useState('{\n  "budget": 60000,\n  "discount_percent": 30\n}');
  const evaluate = useMutation({
    mutationFn: () => {
      let parsed: unknown;
      try {
        parsed = JSON.parse(args);
      } catch {
        throw new Error("Arguments must be valid JSON");
      }
      return post<{ decision: string; risk_level: string; reasons: string[]; violated_rules: string[] }>(
        "api/governance/policy/evaluate",
        { action, arguments: parsed },
      );
    },
  });
  return (
    <Card>
      <CardHeader>
        <CardTitle>Policy lab</CardTitle>
        <CardDescription>Ask the policy engine what it would decide. Nothing is executed or recorded.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <Input value={action} onChange={(e) => setAction(e.target.value)} className="max-w-sm font-mono" />
        <Textarea value={args} onChange={(e) => setArgs(e.target.value)} className="font-mono text-xs" />
        <Button onClick={() => evaluate.mutate()} disabled={evaluate.isPending}>Evaluate</Button>
        {evaluate.error && <ErrorNote error={evaluate.error} />}
        {evaluate.data && (
          <div className="space-y-2 rounded-lg border p-3 text-sm">
            <div className="flex items-center gap-2">
              <StatusBadge value={evaluate.data.decision === "allow" ? "approved" : evaluate.data.decision === "deny" ? "rejected" : "pending"} />
              <span className="font-medium">{evaluate.data.decision.replaceAll("_", " ")}</span>
              <span className="text-muted-foreground">risk</span>
              <StatusBadge value={evaluate.data.risk_level} />
            </div>
            <ul className="list-disc pl-5 text-muted-foreground">
              {evaluate.data.reasons.map((r) => <li key={r}>{r}</li>)}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
