"use client";

import { Loader2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

/** Small presentational helpers shared by the AetherOS pages. */

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-1 text-sm text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex gap-2">{actions}</div>}
    </div>
  );
}

const TONES: Record<string, string> = {
  // statuses
  completed: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  active: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  approved: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  executed: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  resolved: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  consumed: "bg-slate-500/15 text-slate-700 dark:text-slate-300",
  running: "bg-sky-500/15 text-sky-700 dark:text-sky-300",
  planned: "bg-sky-500/15 text-sky-700 dark:text-sky-300",
  draft: "bg-slate-500/15 text-slate-700 dark:text-slate-300",
  pending: "bg-amber-500/15 text-amber-700 dark:text-amber-300",
  waiting_approval: "bg-amber-500/15 text-amber-700 dark:text-amber-300",
  waiting_input: "bg-amber-500/15 text-amber-700 dark:text-amber-300",
  needs_clarification: "bg-amber-500/15 text-amber-700 dark:text-amber-300",
  open: "bg-amber-500/15 text-amber-700 dark:text-amber-300",
  escalated: "bg-orange-500/15 text-orange-700 dark:text-orange-300",
  failed: "bg-red-500/15 text-red-700 dark:text-red-300",
  rejected: "bg-red-500/15 text-red-700 dark:text-red-300",
  blocked: "bg-red-500/15 text-red-700 dark:text-red-300",
  invalidated: "bg-red-500/15 text-red-700 dark:text-red-300",
  expired: "bg-slate-500/15 text-slate-600 dark:text-slate-400",
  cancelled: "bg-slate-500/15 text-slate-600 dark:text-slate-400",
  // risk / qualification
  low: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  medium: "bg-amber-500/15 text-amber-700 dark:text-amber-300",
  high: "bg-orange-500/15 text-orange-700 dark:text-orange-300",
  critical: "bg-red-500/15 text-red-700 dark:text-red-300",
  hot: "bg-red-500/15 text-red-700 dark:text-red-300",
  warm: "bg-amber-500/15 text-amber-700 dark:text-amber-300",
  cold: "bg-sky-500/15 text-sky-700 dark:text-sky-300",
  unqualified: "bg-slate-500/15 text-slate-600 dark:text-slate-400",
};

export function StatusBadge({ value }: { value: string | null | undefined }) {
  if (!value) return <span className="text-muted-foreground">—</span>;
  return (
    <Badge variant="outline" className={cn("border-transparent capitalize", TONES[value])}>
      {value.replaceAll("_", " ")}
    </Badge>
  );
}

export function Stat({ label, value, hint }: { label: string; value: React.ReactNode; hint?: string }) {
  return (
    <Card size="sm">
      <CardHeader>
        <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{label}</p>
        <CardTitle className="text-2xl tabular-nums">{value}</CardTitle>
      </CardHeader>
      {hint && <CardContent className="text-xs text-muted-foreground">{hint}</CardContent>}
    </Card>
  );
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 py-10 text-sm text-muted-foreground">
      <Loader2 className="size-4 animate-spin" /> {label}
    </div>
  );
}

export function ErrorNote({ error }: { error: unknown }) {
  const message = error instanceof Error ? error.message : "Something went wrong";
  return (
    <div className="rounded-md border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive">
      {message}
    </div>
  );
}

export function Empty({ children }: { children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed px-6 py-10 text-center text-sm text-muted-foreground">
      {children}
    </div>
  );
}

export function Table({ head, children }: { head: string[]; children: React.ReactNode }) {
  return (
    <div className="overflow-x-auto rounded-lg border">
      <table className="w-full text-sm">
        <thead className="bg-muted/50 text-left text-xs uppercase tracking-wide text-muted-foreground">
          <tr>
            {head.map((h) => (
              <th key={h} className="px-3 py-2 font-medium">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y">{children}</tbody>
      </table>
    </div>
  );
}

export function Td({ children, className }: { children: React.ReactNode; className?: string }) {
  return <td className={cn("px-3 py-2 align-top", className)}>{children}</td>;
}

export function Textarea(props: React.ComponentProps<"textarea">) {
  return (
    <textarea
      {...props}
      className={cn(
        "min-h-24 w-full rounded-lg border border-input bg-transparent px-3 py-2 text-sm outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50",
        props.className,
      )}
    />
  );
}

export function NativeSelect(props: React.ComponentProps<"select">) {
  return (
    <select
      {...props}
      className={cn(
        "h-8 rounded-lg border border-input bg-transparent px-2 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50",
        props.className,
      )}
    />
  );
}

export function formatMoney(value: string | number | null | undefined, currency = "PKR") {
  const n = Number(value ?? 0);
  return `${currency} ${n.toLocaleString(undefined, { maximumFractionDigits: 0 })}`;
}

export function timeAgo(iso: string) {
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 60) return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}
