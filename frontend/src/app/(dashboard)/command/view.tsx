"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Play, Send, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import {
  Empty,
  ErrorNote,
  Loading,
  PageHeader,
  StatusBadge,
  Textarea,
  timeAgo,
} from "@/components/aos/ui";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { get, post } from "@/lib/aos/client";
import type { Goal, Page, WorkflowRun } from "@/lib/aos/types";

const EXAMPLES = [
  "Sell my products in Lahore with 100k budget",
  "Get me 50 new leads and follow up with them",
  "Help me respond to customer complaints faster",
  "Give me a weekly performance report",
];

export function CommandView() {
  const qc = useQueryClient();
  const [text, setText] = useState("");
  const [selected, setSelected] = useState<string | null>(null);

  const goals = useQuery({ queryKey: ["goals"], queryFn: () => get<Page<Goal>>("api/goals?limit=20") });
  const submit = useMutation({
    mutationFn: (goal: string) => post<Goal>("api/goals", { goal }),
    onSuccess: (g) => {
      setText("");
      setSelected(g.id);
      qc.invalidateQueries({ queryKey: ["goals"] });
    },
  });

  const current = goals.data?.items.find((g) => g.id === selected) ?? goals.data?.items[0];

  return (
    <div>
      <PageHeader
        title="Command center"
        description="Describe a business goal in plain language. AetherOS plans it, asks what's missing, and waits for your approval on anything risky."
      />
      <Card>
        <CardContent className="space-y-3 pt-4">
          <Textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="e.g. Sell my vitamin C serum to young professionals in Lahore with Rs 100,000 for 2 weeks"
            maxLength={2000}
          />
          <div className="flex flex-wrap items-center gap-2">
            {EXAMPLES.map((ex) => (
              <button
                key={ex}
                type="button"
                onClick={() => setText(ex)}
                className="rounded-full border px-3 py-1 text-xs text-muted-foreground hover:bg-accent hover:text-foreground"
              >
                {ex}
              </button>
            ))}
            <Button
              className="ml-auto"
              onClick={() => submit.mutate(text)}
              disabled={text.trim().length < 3 || submit.isPending}
            >
              <Send className="size-4" /> {submit.isPending ? "Planning…" : "Plan it"}
            </Button>
          </div>
          {submit.error && <ErrorNote error={submit.error} />}
        </CardContent>
      </Card>

      <div className="mt-6 grid gap-6 lg:grid-cols-[280px_1fr]">
        <div className="space-y-2">
          <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">Goals</p>
          {goals.isLoading && <Loading />}
          {goals.data?.items.length === 0 && <Empty>No goals yet.</Empty>}
          {goals.data?.items.map((g) => (
            <button
              key={g.id}
              type="button"
              onClick={() => setSelected(g.id)}
              className={`w-full rounded-lg border p-3 text-left text-sm transition-colors hover:bg-accent/50 ${current?.id === g.id ? "border-primary bg-accent/40" : ""}`}
            >
              <p className="line-clamp-2">{g.natural_language}</p>
              <div className="mt-2 flex items-center justify-between">
                <StatusBadge value={g.status} />
                <span className="text-xs text-muted-foreground">{timeAgo(g.created_at)}</span>
              </div>
            </button>
          ))}
        </div>
        {current ? <GoalDetail key={current.id} goal={current} /> : null}
      </div>
    </div>
  );
}

function GoalDetail({ goal }: { goal: Goal }) {
  const qc = useQueryClient();
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const plan = goal.plan;

  const clarify = useMutation({
    mutationFn: () => post<Goal>(`api/goals/${goal.id}/clarify`, { answers }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["goals"] }),
  });
  const execute = useMutation({
    mutationFn: () =>
      post<{ goal: Goal; workflow_run: WorkflowRun | null }>(`api/goals/${goal.id}/execute`),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ["goals"] });
      qc.invalidateQueries({ queryKey: ["approvals"] });
      const status = res.workflow_run?.status;
      toast.success(
        status === "waiting_approval"
          ? "Plan running — waiting for your approval on a risky step"
          : `Workflow ${status ?? "started"}`,
      );
    },
  });
  const run = useQuery({
    queryKey: ["run", goal.workflow_run_id],
    queryFn: () => get<WorkflowRun>(`api/workflows/runs/${goal.workflow_run_id}`),
    enabled: !!goal.workflow_run_id,
  });

  const blocking = plan.clarifying_questions.filter((q) => q.blocking !== false);

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="secondary" className="capitalize">{goal.intent.replaceAll("_", " ")}</Badge>
          <StatusBadge value={goal.status} />
          <span className="text-xs text-muted-foreground">risk</span>
          <StatusBadge value={plan.risk_level} />
          <span className="ml-auto text-xs text-muted-foreground">
            est. AI cost ${goal.estimated_cost_usd.toFixed(4)}
          </span>
        </div>
        <CardTitle className="mt-2 text-base">{goal.natural_language}</CardTitle>
        {plan.summary && <CardDescription>{plan.summary}</CardDescription>}
      </CardHeader>
      <CardContent className="space-y-6">
        {Object.keys(goal.slots).length > 0 && (
          <div className="flex flex-wrap gap-2 text-xs">
            {Object.entries(goal.slots)
              .filter(([, v]) => v !== null && v !== "" && !(Array.isArray(v) && v.length === 0))
              .map(([k, v]) => (
                <span key={k} className="rounded-md bg-muted px-2 py-1">
                  <span className="text-muted-foreground">{k}:</span> {Array.isArray(v) ? v.join(", ") : String(v)}
                </span>
              ))}
          </div>
        )}

        {plan.clarifying_questions.length > 0 && goal.status !== "completed" && (
          <div className="space-y-3 rounded-lg border border-amber-500/30 bg-amber-500/5 p-4">
            <p className="text-sm font-medium">
              {blocking.length ? "A few details are needed before this can run" : "Optional details that would improve the plan"}
            </p>
            {plan.clarifying_questions.map((q) => (
              <div key={q.slot} className="grid gap-1">
                <label className="text-sm" htmlFor={`q-${q.slot}`}>
                  {q.question} {q.blocking === false && <span className="text-xs text-muted-foreground">(optional)</span>}
                </label>
                <Input
                  id={`q-${q.slot}`}
                  value={answers[q.slot] ?? ""}
                  onChange={(e) => setAnswers({ ...answers, [q.slot]: e.target.value })}
                />
              </div>
            ))}
            <Button variant="outline" size="sm" onClick={() => clarify.mutate()} disabled={clarify.isPending}>
              Update plan
            </Button>
            {clarify.error && <ErrorNote error={clarify.error} />}
          </div>
        )}

        <div>
          <p className="mb-2 text-sm font-medium">Plan</p>
          <ol className="space-y-2">
            {plan.steps.map((s, i) => (
              <li key={s.id} className="flex gap-3 rounded-lg border p-3 text-sm">
                <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-muted text-xs">{i + 1}</span>
                <div className="flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">{s.name}</span>
                    <span className="text-xs text-muted-foreground">{s.agent} agent</span>
                    {s.tool && <code className="rounded bg-muted px-1.5 text-xs">{s.tool}</code>}
                    {s.requires_approval && (
                      <span className="flex items-center gap-1 text-xs text-amber-600 dark:text-amber-400">
                        <ShieldAlert className="size-3" /> needs approval
                      </span>
                    )}
                  </div>
                  <p className="text-muted-foreground">{s.description}</p>
                </div>
                <StatusBadge value={s.risk_level} />
              </li>
            ))}
          </ol>
        </div>

        {plan.must_not_execute.length > 0 && (
          <p className="text-xs text-muted-foreground">
            Never executed automatically: {plan.must_not_execute.map((t) => <code key={t} className="mx-0.5 rounded bg-muted px-1">{t}</code>)}
          </p>
        )}

        <div className="flex items-center gap-3 border-t pt-4">
          {goal.workflow_run_id ? (
            <>
              <span className="text-sm">Workflow</span>
              <StatusBadge value={run.data?.status ?? goal.status} />
              <Link className="text-sm underline" href={`/workflows/${goal.workflow_run_id}`}>
                Open run
              </Link>
              {run.data?.status === "waiting_approval" && (
                <Link className="text-sm underline" href="/approvals">Review approvals</Link>
              )}
            </>
          ) : (
            <Button onClick={() => execute.mutate()} disabled={!plan.plan_valid || execute.isPending}>
              <Play className="size-4" /> {execute.isPending ? "Running…" : "Approve plan & run"}
            </Button>
          )}
          {!plan.plan_valid && !goal.workflow_run_id && (
            <span className="text-sm text-muted-foreground">Answer the required questions first.</span>
          )}
          {execute.error && <ErrorNote error={execute.error} />}
        </div>
      </CardContent>
    </Card>
  );
}
