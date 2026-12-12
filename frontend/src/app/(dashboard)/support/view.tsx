"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldAlert } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Empty, ErrorNote, Loading, PageHeader, StatusBadge, Textarea, timeAgo } from "@/components/aos/ui";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { get, post } from "@/lib/aos/client";
import type { Page, Ticket } from "@/lib/aos/types";

export function SupportView() {
  const qc = useQueryClient();
  const tickets = useQuery({ queryKey: ["tickets"], queryFn: () => get<Page<Ticket>>("api/support/tickets?limit=100") });
  const create = useMutation({
    mutationFn: (body: Record<string, unknown>) => post<{ ticket: Ticket }>("api/support/tickets", body),
    onSuccess: (res) => {
      toast.success(`Classified as ${res.ticket.intent ?? "…"} — ${res.ticket.resolution_route ?? "processing"}`);
      qc.invalidateQueries({ queryKey: ["tickets"] });
    },
  });

  function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const f = Object.fromEntries(new FormData(form));
    create.mutate(
      { customer_name: f.customer_name, customer_email: f.customer_email || null, subject: f.subject, message: f.message },
      { onSuccess: () => form.reset() },
    );
  }

  return (
    <div>
      <PageHeader title="Support" description="Tickets are classified (intent, urgency, risk), answered from your knowledge base, or escalated to a human." />
      <Card className="mb-6">
        <CardHeader><CardTitle>New ticket</CardTitle></CardHeader>
        <CardContent>
          <form onSubmit={onSubmit} className="grid gap-3 md:grid-cols-3">
            <div className="grid gap-1"><Label htmlFor="customer_name">Customer</Label><Input id="customer_name" name="customer_name" required /></div>
            <div className="grid gap-1"><Label htmlFor="customer_email">Email</Label><Input id="customer_email" name="customer_email" type="email" /></div>
            <div className="grid gap-1"><Label htmlFor="subject">Subject</Label><Input id="subject" name="subject" required /></div>
            <div className="grid gap-1 md:col-span-3"><Label htmlFor="message">Message</Label><Textarea id="message" name="message" required placeholder="Where is my order? It has been 5 days." /></div>
            <div><Button type="submit" disabled={create.isPending}>{create.isPending ? "Triaging…" : "Submit & triage"}</Button></div>
            {create.error && <ErrorNote error={create.error} />}
          </form>
        </CardContent>
      </Card>
      {tickets.isLoading && <Loading />}
      {tickets.error && <ErrorNote error={tickets.error} />}
      {tickets.data?.items.length === 0 && <Empty>No tickets yet.</Empty>}
      <div className="space-y-4">
        {tickets.data?.items.map((t) => <TicketCard key={t.id} ticket={t} />)}
      </div>
    </div>
  );
}

function TicketCard({ ticket: t }: { ticket: Ticket }) {
  const qc = useQueryClient();
  const [reply, setReply] = useState(t.draft_reply ?? "");
  const send = useMutation({
    mutationFn: () => post<{ send_status: string | null }>(`api/support/tickets/${t.id}/reply`, { reply, send: true }),
    onSuccess: (r) => {
      toast.success(r.send_status === "approval_required" ? "Reply queued for approval" : "Reply sent");
      qc.invalidateQueries({ queryKey: ["tickets"] });
    },
  });
  const close = useMutation({
    mutationFn: () => post(`api/support/tickets/${t.id}/close`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["tickets"] }),
  });
  const open = !["resolved", "closed"].includes(t.status);

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center gap-2">
          <CardTitle className="flex-1 text-base">{t.subject}</CardTitle>
          {t.injection_flagged && (
            <span className="flex items-center gap-1 text-xs text-destructive"><ShieldAlert className="size-3" /> injection attempt</span>
          )}
          <StatusBadge value={t.intent} />
          <StatusBadge value={t.risk_level} />
          <StatusBadge value={t.status} />
        </div>
        <p className="text-xs text-muted-foreground">
          {t.customer_name} · urgency {t.urgency ?? "—"} · route {t.resolution_route ?? "—"} · {timeAgo(t.created_at)}
        </p>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        <p className="rounded-md bg-muted p-3">{t.message}</p>
        {t.final_reply ? (
          <p className="border-l-2 border-emerald-500 pl-3">{t.final_reply}</p>
        ) : (
          open && (
            <>
              <Textarea value={reply} onChange={(e) => setReply(e.target.value)} placeholder="Reply…" />
              <div className="flex gap-2">
                <Button size="sm" onClick={() => send.mutate()} disabled={!reply.trim() || send.isPending}>Send reply</Button>
                <Button size="sm" variant="ghost" onClick={() => close.mutate()}>Close</Button>
              </div>
              {send.error && <ErrorNote error={send.error} />}
            </>
          )
        )}
      </CardContent>
    </Card>
  );
}
