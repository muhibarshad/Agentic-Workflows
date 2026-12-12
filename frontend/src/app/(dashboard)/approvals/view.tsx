"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, ChevronsUp, Fingerprint, X } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { Empty, ErrorNote, Loading, NativeSelect, PageHeader, StatusBadge, timeAgo } from "@/components/aos/ui";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { get, post } from "@/lib/aos/client";
import type { Approval } from "@/lib/aos/types";

type Decision = {
  approval: Approval;
  workflow_run_id: string | null;
  workflow_status: string | null;
};

export function ApprovalsView() {
  const [status, setStatus] = useState("pending");
  const list = useQuery({
    queryKey: ["approvals", status],
    queryFn: () => get<Approval[]>(`api/approvals${status ? `?status=${status}` : ""}`),
    refetchInterval: 10_000,
  });

  return (
    <div>
      <PageHeader
        title="Approvals"
        description="Risky actions wait here. An approval is bound to the exact arguments shown — if anything changes, it is invalidated and must be re-approved."
        actions={
          <NativeSelect value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter">
            <option value="pending">Pending</option>
            <option value="approved">Approved</option>
            <option value="consumed">Executed</option>
            <option value="rejected">Rejected</option>
            <option value="invalidated">Invalidated</option>
            <option value="expired">Expired</option>
            <option value="">All</option>
          </NativeSelect>
        }
      />
      {list.isLoading && <Loading />}
      {list.error && <ErrorNote error={list.error} />}
      {list.data?.length === 0 && <Empty>Nothing {status || "here"}. Agents will queue risky actions for you.</Empty>}
      <div className="space-y-4">
        {list.data?.map((a) => <ApprovalCard key={a.id} approval={a} />)}
      </div>
    </div>
  );
}

function ApprovalCard({ approval: a }: { approval: Approval }) {
  const qc = useQueryClient();
  const [note, setNote] = useState("");
  const decide = useMutation({
    mutationFn: (kind: "approve" | "reject" | "escalate") =>
      post<Decision | Approval>(`api/approvals/${a.id}/${kind}`, { note: note || null }),
    onSuccess: (res, kind) => {
      const d = res as Decision;
      toast.success(
        kind === "approve"
          ? `Approved${d.workflow_status ? ` — workflow ${d.workflow_status.replaceAll("_", " ")}` : ""}`
          : kind === "reject"
            ? "Rejected"
            : "Escalated to the owner",
      );
      qc.invalidateQueries({ queryKey: ["approvals"] });
      qc.invalidateQueries({ queryKey: ["kpis"] });
    },
  });
  const pending = a.status === "pending";

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center gap-2">
          <CardTitle className="font-mono text-base">{a.action}</CardTitle>
          <StatusBadge value={a.risk_level} />
          <StatusBadge value={a.status} />
          <span className="ml-auto text-xs text-muted-foreground">
            requested by {a.requested_by} · {timeAgo(a.created_at)}
            {pending && ` · expires ${new Date(a.expires_at).toLocaleString()}`}
          </span>
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        {a.reason && <p className="text-sm">{a.reason}</p>}
        <pre className="max-h-64 overflow-auto rounded-md bg-muted p-3 text-xs">{JSON.stringify(a.arguments, null, 2)}</pre>
        <p className="flex items-center gap-1 text-xs text-muted-foreground">
          <Fingerprint className="size-3" /> args sha256 {a.arguments_hash.slice(0, 16)}…
          {a.workflow_run_id && (
            <>
              {" · "}
              <Link href={`/workflows/${a.workflow_run_id}`} className="underline">workflow run</Link>
            </>
          )}
        </p>
        {a.decision_note && <p className="text-sm text-muted-foreground">Note: {a.decision_note}</p>}
        {pending && (
          <div className="flex flex-wrap items-center gap-2 border-t pt-3">
            <Input
              className="max-w-sm"
              placeholder="Optional note"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              maxLength={1000}
            />
            <Button onClick={() => decide.mutate("approve")} disabled={decide.isPending}>
              <Check className="size-4" /> Approve
            </Button>
            <Button variant="destructive" onClick={() => decide.mutate("reject")} disabled={decide.isPending}>
              <X className="size-4" /> Reject
            </Button>
            <Button variant="ghost" onClick={() => decide.mutate("escalate")} disabled={decide.isPending}>
              <ChevronsUp className="size-4" /> Escalate
            </Button>
          </div>
        )}
        {decide.error && <ErrorNote error={decide.error} />}
      </CardContent>
    </Card>
  );
}
