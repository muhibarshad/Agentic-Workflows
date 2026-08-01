"use client";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

import type { ConnectionStatus } from "../hooks/use-detection-socket";

const PRESENTATION: Record<
  ConnectionStatus,
  { label: string; dot: string; variant: "secondary" | "destructive" | "outline" }
> = {
  idle: { label: "Not detecting", dot: "bg-muted-foreground", variant: "outline" },
  connecting: { label: "Connecting…", dot: "bg-amber-500 animate-pulse", variant: "secondary" },
  connected: { label: "Detecting", dot: "bg-green-500 animate-pulse", variant: "secondary" },
  reconnecting: { label: "Reconnecting…", dot: "bg-amber-500 animate-pulse", variant: "secondary" },
  closed: { label: "Stopped", dot: "bg-muted-foreground", variant: "outline" },
  error: { label: "Error", dot: "bg-destructive", variant: "destructive" },
};

/** Connection state ka chhota visual indicator — har state ka apna rang aur dot. */
export function ConnectionBadge({ status }: { status: ConnectionStatus }) {
  const { label, dot, variant } = PRESENTATION[status];

  return (
    <Badge variant={variant} className="gap-1.5">
      <span className={cn("size-1.5 rounded-full", dot)} />
      {label}
    </Badge>
  );
}
