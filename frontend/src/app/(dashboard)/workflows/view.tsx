"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Play } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { WorkflowGraph } from "@/components/aos/workflow-graph";
import {
  Empty,
  ErrorNote,
  Loading,
  NativeSelect,
  PageHeader,
  StatusBadge,
  Table,
  Td,
  timeAgo,
} from "@/components/aos/ui";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { get, post } from "@/lib/aos/client";
import type { Page, WorkflowDefinition, WorkflowRun } from "@/lib/aos/types";

export function WorkflowsView() {
  const qc = useQueryClient();
  const [status, setStatus] = useState("");
  const defs = useQuery({
    queryKey: ["workflow-defs"],
    queryFn: () => get<WorkflowDefinition[]>("api/workflows/definitions"),
    staleTime: Infinity,
  });
  const runs = useQuery({
    queryKey: ["runs", status],
    queryFn: () =>
      get<Page<WorkflowRun>>(`api/workflows/runs?limit=50${status ? `&status=${status}` : ""}`),
    refetchInterval: 10_000,
  });
  const report = useMutation({
    mutationFn: () => post<WorkflowRun>("api/workflows/runs", { workflow: "executive_report", input: {} }),
    onSuccess: (r) => {
      toast.success(`Executive report ${r.status}`);
      qc.invalidateQueries({ queryKey: ["runs"] });
    },
  });

  return (
    <div>
      <PageHeader
        title="Workflows"
        description="Durable, checkpointed agent workflows. Every node is saved, so a crash resumes from the last step and approvals pause safely."
        actions={
          <Button variant="outline" onClick={() => report.mutate()} disabled={report.isPending}>
            <Play className="size-4" /> Run executive report
          </Button>
        }
      />

      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-lg font-semibold">Runs</h2>
        <NativeSelect value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter by status">
          <option value="">All statuses</option>
          {["running", "waiting_approval", "waiting_input", "completed", "failed", "blocked", "cancelled"].map((s) => (
            <option key={s} value={s}>{s.replaceAll("_", " ")}</option>
          ))}
        </NativeSelect>
      </div>
      {runs.isLoading && <Loading />}
      {runs.error && <ErrorNote error={runs.error} />}
      {runs.data?.items.length === 0 && <Empty>No workflow runs match.</Empty>}
      {runs.data && runs.data.items.length > 0 && (
        <Table head={["Workflow", "Status", "Current node", "Steps", "Duration", "Started"]}>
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
              <Td>{r.duration_ms != null ? `${r.duration_ms} ms` : "—"}</Td>
              <Td className="text-muted-foreground">{timeAgo(r.created_at)}</Td>
            </tr>
          ))}
        </Table>
      )}

      <h2 className="mt-10 mb-3 text-lg font-semibold">Definitions</h2>
      {defs.isLoading && <Loading />}
      <div className="grid gap-4 md:grid-cols-2">
        {defs.data?.map((d) => (
          <Card key={d.name}>
            <CardHeader>
              <CardTitle className="capitalize">{d.name.replaceAll("_", " ")}</CardTitle>
              <CardDescription>{d.description} · v{d.version}</CardDescription>
            </CardHeader>
            <CardContent>
              <WorkflowGraph graph={d.graph} />
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
