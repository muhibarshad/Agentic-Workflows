"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BadgeCheck, XCircle } from "lucide-react";
import Link from "next/link";

import { WorkflowGraph } from "@/components/aos/workflow-graph";
import { ErrorNote, Loading, PageHeader, StatusBadge, Table, Td } from "@/components/aos/ui";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { get, post } from "@/lib/aos/client";
import type { Checkpoint, WorkflowDefinition, WorkflowRunDetail } from "@/lib/aos/types";

const ACTIVE = ["running", "pending", "queued"];

export function RunView({ id }: { id: string }) {
  const qc = useQueryClient();
  const run = useQuery({
    queryKey: ["run-detail", id],
    queryFn: () => get<WorkflowRunDetail>(`api/workflows/runs/${id}`),
    refetchInterval: (q) => (q.state.data && ACTIVE.includes(q.state.data.status) ? 2000 : false),
  });
  const checkpoints = useQuery({
    queryKey: ["checkpoints", id],
    queryFn: () => get<Checkpoint[]>(`api/workflows/runs/${id}/checkpoints`),
  });
  const defs = useQuery({
    queryKey: ["workflow-defs"],
    queryFn: () => get<WorkflowDefinition[]>("api/workflows/definitions"),
    staleTime: Infinity,
  });
  const cancel = useMutation({
    mutationFn: () => post(`api/workflows/runs/${id}/cancel`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["run-detail", id] }),
  });

  if (run.isLoading) return <Loading />;
  if (run.error) return <ErrorNote error={run.error} />;
  const r = run.data!;
  const def = defs.data?.find((d) => d.name === r.workflow_name);
  const visited = (checkpoints.data ?? []).map((c) => c.node);
  const interrupt = r.interrupt as { type?: string; approval_id?: string; action?: string; reason?: string } | null;

  return (
    <div>
      <PageHeader
        title={r.workflow_name.replaceAll("_", " ")}
        description={`Run ${r.id.slice(0, 8)} · v${r.workflow_version} · ${r.steps_executed} steps${r.duration_ms != null ? ` · ${r.duration_ms} ms` : ""}`}
        actions={
          !["completed", "failed", "cancelled", "blocked"].includes(r.status) && (
            <Button variant="outline" onClick={() => cancel.mutate()} disabled={cancel.isPending}>
              <XCircle className="size-4" /> Cancel run
            </Button>
          )
        }
      />
      <div className="mb-6 flex flex-wrap items-center gap-3">
        <StatusBadge value={r.status} />
        {r.error && <span className="text-sm text-destructive">{r.error}</span>}
        {r.status === "waiting_approval" && (
          <Link href="/approvals" className="flex items-center gap-1 text-sm underline">
            <BadgeCheck className="size-4" /> Waiting on {interrupt?.action ?? "an approval"} — review
          </Link>
        )}
      </div>

      <div className="grid gap-6 lg:grid-cols-[320px_1fr]">
        <Card>
          <CardHeader>
            <CardTitle>Graph</CardTitle>
          </CardHeader>
          <CardContent>
            {def ? <WorkflowGraph graph={def.graph} visited={visited} current={r.next_node ?? r.current_node} /> : <Loading />}
          </CardContent>
        </Card>

        <div className="space-y-6">
          {r.report && (
            <Card>
              <CardHeader>
                <CardTitle>Report</CardTitle>
              </CardHeader>
              <CardContent>
                <pre className="max-h-96 overflow-auto rounded-md bg-muted p-3 text-xs">
                  {JSON.stringify(r.report, null, 2)}
                </pre>
              </CardContent>
            </Card>
          )}
          <div>
            <h2 className="mb-2 text-sm font-medium">Checkpoints</h2>
            <Table head={["#", "Node", "Next", "Status", "At"]}>
              {(checkpoints.data ?? []).map((c) => (
                <tr key={c.sequence}>
                  <Td>{c.sequence}</Td>
                  <Td className="font-mono text-xs">{c.node}</Td>
                  <Td className="font-mono text-xs">{c.next_node ?? "—"}</Td>
                  <Td><StatusBadge value={c.status} /></Td>
                  <Td className="text-muted-foreground">{new Date(c.created_at).toLocaleTimeString()}</Td>
                </tr>
              ))}
            </Table>
          </div>
          <details className="rounded-lg border p-3 text-sm">
            <summary className="cursor-pointer font-medium">Input & state</summary>
            <pre className="mt-2 max-h-96 overflow-auto rounded-md bg-muted p-3 text-xs">
              {JSON.stringify({ input: r.input, state: r.state }, null, 2)}
            </pre>
          </details>
        </div>
      </div>
    </div>
  );
}
