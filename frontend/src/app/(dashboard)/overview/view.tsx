"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { BadgeCheck, FileBarChart } from "lucide-react";
import Link from "next/link";

import {
  Empty,
  ErrorNote,
  Loading,
  PageHeader,
  Stat,
  StatusBadge,
  Table,
  Td,
  timeAgo,
} from "@/components/aos/ui";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { get, post } from "@/lib/aos/client";
import type { Page, WorkflowRun } from "@/lib/aos/types";

type Kpis = Record<string, number>;
type Report = {
  kpis: Kpis;
  summary: string;
  anomalies: { kpi: string; value: number; z_score?: number; direction?: string }[];
  recommendations: string[];
};

const pct = (v?: number) => `${Math.round((v ?? 0) * 100)}%`;

export function OverviewView() {
  const kpis = useQuery({ queryKey: ["kpis"], queryFn: () => get<Kpis>("api/analytics/kpis") });
  const runs = useQuery({
    queryKey: ["runs", "recent"],
    queryFn: () => get<Page<WorkflowRun>>("api/workflows/runs?limit=8"),
  });
  const report = useMutation({ mutationFn: () => post<Report>("api/analytics/report") });

  return (
    <div>
      <PageHeader
        title="Overview"
        description="Live KPIs computed from your workspace data."
        actions={
          <Button variant="outline" onClick={() => report.mutate()} disabled={report.isPending}>
            <FileBarChart className="size-4" />
            {report.isPending ? "Analyzing…" : "Executive report"}
          </Button>
        }
      />

      {kpis.isLoading && <Loading />}
      {kpis.error && <ErrorNote error={kpis.error} />}
      {kpis.data && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label="Pending approvals" value={kpis.data.pending_approvals ?? 0} />
          <Stat label="Leads" value={kpis.data.leads_total ?? 0} hint={`${pct(kpis.data.hot_lead_ratio)} hot`} />
          <Stat label="Active campaigns" value={kpis.data.campaigns_active ?? 0} hint={`${kpis.data.campaigns_draft ?? 0} drafts`} />
          <Stat label="Open tickets" value={kpis.data.open_tickets ?? 0} hint={`${pct(kpis.data.support_auto_resolution_rate)} auto-resolved`} />
          <Stat label="Gross margin" value={`${Math.round(kpis.data.gross_margin_percent ?? 0)}%`} />
          <Stat label="Low-stock items" value={kpis.data.low_stock_items ?? 0} hint={`${pct(kpis.data.stockout_rate)} stockout`} />
          <Stat label="Workflow completion" value={pct(kpis.data.workflow_completion_rate)} hint={`${kpis.data.workflow_runs_total ?? 0} runs`} />
          <Stat label="AI cost" value={`$${(kpis.data.cost_total_usd ?? 0).toFixed(4)}`} hint="offline engine = $0" />
        </div>
      )}

      {report.error && <div className="mt-6"><ErrorNote error={report.error} /></div>}
      {report.data && (
        <Card className="mt-6">
          <CardHeader>
            <CardTitle>Executive report</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 text-sm">
            <p>{report.data.summary}</p>
            {report.data.anomalies.length > 0 && (
              <div>
                <p className="mb-1 font-medium">Anomalies</p>
                <ul className="list-disc pl-5">
                  {report.data.anomalies.map((a) => (
                    <li key={a.kpi}>
                      {a.kpi.replaceAll("_", " ")}: {a.value} {a.direction ? `(${a.direction})` : ""}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {report.data.recommendations.length > 0 && (
              <div>
                <p className="mb-1 font-medium">Recommendations</p>
                <ul className="list-disc pl-5">
                  {report.data.recommendations.map((r) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <div className="mt-8 mb-3 flex items-center justify-between">
        <h2 className="text-lg font-semibold">Recent workflow runs</h2>
        <Link href="/approvals" className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
          <BadgeCheck className="size-4" /> Approval queue
        </Link>
      </div>
      {runs.isLoading && <Loading />}
      {runs.data && runs.data.items.length === 0 && (
        <Empty>
          No runs yet. Give AetherOS a goal in the <Link className="underline" href="/command">Command</Link> center.
        </Empty>
      )}
      {runs.data && runs.data.items.length > 0 && (
        <Table head={["Workflow", "Status", "Node", "Steps", "Started"]}>
          {runs.data.items.map((r) => (
            <tr key={r.id} className="hover:bg-muted/30">
              <Td>
                <Link className="font-medium hover:underline" href={`/workflows/${r.id}`}>
                  {r.workflow_name.replaceAll("_", " ")}
                </Link>
              </Td>
              <Td><StatusBadge value={r.status} /></Td>
              <Td className="font-mono text-xs">{r.current_node ?? "—"}</Td>
              <Td>{r.steps_executed}</Td>
              <Td className="text-muted-foreground">{timeAgo(r.created_at)}</Td>
            </tr>
          ))}
        </Table>
      )}
    </div>
  );
}
