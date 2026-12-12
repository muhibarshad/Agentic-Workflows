"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { Empty, ErrorNote, Loading, NativeSelect, PageHeader, StatusBadge, Table, Td, Textarea, timeAgo } from "@/components/aos/ui";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { get, post } from "@/lib/aos/client";
import type { Lead, Page, WorkflowRun } from "@/lib/aos/types";

type FollowUp = { id: string; lead_id: string | null; title: string; channel: string; due_at: string; status: string };

export function LeadsView() {
  const qc = useQueryClient();
  const [qualification, setQualification] = useState("");
  const leads = useQuery({
    queryKey: ["leads", qualification],
    queryFn: () => get<Page<Lead>>(`api/leads?limit=100${qualification ? `&qualification=${qualification}` : ""}`),
  });
  const followups = useQuery({ queryKey: ["followups"], queryFn: () => get<FollowUp[]>("api/leads/followups") });
  const create = useMutation({
    mutationFn: (body: Record<string, unknown>) => post<{ lead: Lead; workflow_run: WorkflowRun | null }>("api/leads", body),
    onSuccess: (res) => {
      toast.success(`Lead captured — lead-to-sale workflow ${res.workflow_run?.status ?? "queued"}`);
      qc.invalidateQueries({ queryKey: ["leads"] });
      qc.invalidateQueries({ queryKey: ["followups"] });
    },
  });

  function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const f = Object.fromEntries(new FormData(form));
    create.mutate(
      {
        full_name: f.full_name,
        email: f.email || null,
        phone: f.phone || null,
        company: f.company || null,
        message: f.message || null,
        budget: f.budget || null,
        timeline_days: f.timeline_days ? Number(f.timeline_days) : null,
        is_decision_maker: f.is_decision_maker === "on",
        source: "manual",
      },
      { onSuccess: () => form.reset() },
    );
  }

  return (
    <div>
      <PageHeader title="Leads" description="Captured leads are enriched, BANT-scored (0-100), routed and followed up automatically." />
      <Card className="mb-6">
        <CardHeader><CardTitle>Capture a lead</CardTitle></CardHeader>
        <CardContent>
          <form onSubmit={onSubmit} className="grid gap-3 md:grid-cols-4">
            <div className="grid gap-1"><Label htmlFor="full_name">Name</Label><Input id="full_name" name="full_name" required /></div>
            <div className="grid gap-1"><Label htmlFor="email">Email</Label><Input id="email" name="email" type="email" /></div>
            <div className="grid gap-1"><Label htmlFor="phone">Phone</Label><Input id="phone" name="phone" /></div>
            <div className="grid gap-1"><Label htmlFor="company">Company</Label><Input id="company" name="company" /></div>
            <div className="grid gap-1 md:col-span-2"><Label htmlFor="message">Message</Label><Textarea id="message" name="message" className="min-h-16" /></div>
            <div className="grid gap-1"><Label htmlFor="budget">Budget</Label><Input id="budget" name="budget" type="number" min="0" /></div>
            <div className="grid gap-1"><Label htmlFor="timeline_days">Timeline (days)</Label><Input id="timeline_days" name="timeline_days" type="number" min="0" /></div>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" name="is_decision_maker" /> Decision maker</label>
            <div className="md:col-span-3">
              <Button type="submit" disabled={create.isPending}>{create.isPending ? "Scoring…" : "Capture & qualify"}</Button>
              {create.error && <span className="ml-3 text-sm text-destructive">{create.error.message}</span>}
            </div>
          </form>
        </CardContent>
      </Card>

      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-lg font-semibold">Pipeline</h2>
        <NativeSelect value={qualification} onChange={(e) => setQualification(e.target.value)} aria-label="Qualification">
          <option value="">All</option>
          {["hot", "warm", "cold", "unqualified"].map((q) => <option key={q} value={q}>{q}</option>)}
        </NativeSelect>
      </div>
      {leads.isLoading && <Loading />}
      {leads.error && <ErrorNote error={leads.error} />}
      {leads.data?.items.length === 0 && <Empty>No leads yet.</Empty>}
      {leads.data && leads.data.items.length > 0 && (
        <Table head={["Lead", "Score", "Qualification", "Status", "Source", "Captured"]}>
          {leads.data.items.map((l) => (
            <tr key={l.id}>
              <Td>
                <p className="font-medium">{l.full_name}</p>
                <p className="text-xs text-muted-foreground">{[l.company, l.email].filter(Boolean).join(" · ")}</p>
              </Td>
              <Td>
                <span className="font-semibold tabular-nums">{l.score ?? "—"}</span>
                {Object.keys(l.score_breakdown ?? {}).length > 0 && (
                  <p className="text-xs text-muted-foreground">
                    {Object.entries(l.score_breakdown).map(([k, v]) => `${k[0].toUpperCase()}${v}`).join(" ")}
                  </p>
                )}
              </Td>
              <Td><StatusBadge value={l.qualification} /></Td>
              <Td><StatusBadge value={l.status} /></Td>
              <Td>{l.source}</Td>
              <Td className="text-muted-foreground">{timeAgo(l.created_at)}</Td>
            </tr>
          ))}
        </Table>
      )}

      <h2 className="mt-8 mb-3 text-lg font-semibold">Follow-up tasks</h2>
      {followups.data?.length === 0 && <Empty>No follow-ups scheduled.</Empty>}
      {followups.data && followups.data.length > 0 && (
        <Table head={["Task", "Channel", "Due", "Status"]}>
          {followups.data.map((t) => (
            <tr key={t.id}>
              <Td>{t.title}</Td>
              <Td>{t.channel}</Td>
              <Td>{new Date(t.due_at).toLocaleString()}</Td>
              <Td><StatusBadge value={t.status} /></Td>
            </tr>
          ))}
        </Table>
      )}
    </div>
  );
}
