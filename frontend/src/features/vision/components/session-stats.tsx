"use client";

import { useEffect, useState } from "react";

import { Separator } from "@/components/ui/separator";
import { cn } from "@/lib/utils";

import type { DetectionResult, SessionStats } from "../hooks/use-detection-socket";
import { styleForAge } from "../lib/draw";

interface SessionStatsPanelProps {
  stats: SessionStats;
  result: DetectionResult | null;
  isLive: boolean;
}

/**
 * Live session HUD.
 *
 * Yeh sirf "nice to have" numbers nahi hain. ~5s latency wale system mein user
 * ko yeh dekhna CHAHIYE ke box kitna purana hai, warna woh samjhega ke UI tooti
 * hui hai. Latency aur box ki umar dikhana slowness ko ek samajh mein aane wali
 * cheez bana deta hai — "system kharab hai" ki jagah "model soch raha hai".
 */
export function SessionStatsPanel({
  stats,
  result,
  isLive,
}: SessionStatsPanelProps) {
  /**
   * Box ki umar har 100ms tick karti hai — HUD ke liye itni granularity kaafi
   * hai aur re-renders 10/sec tak mehdood rehte hain.
   *
   * `now` ko state mein rakhte hain, `ageMs` ko nahi: effect sirf clock aage
   * barhata hai aur age render ke waqt derive hoti hai. Isse effect ko `result`
   * par depend nahi karna parta, aur naya result aate hi age khud-ba-khud sahi
   * ho jati hai (koi synchronous reset setState nahi chahiye).
   */
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 100);
    return () => clearInterval(id);
  }, []);

  const ageMs = result ? Math.max(0, now - result.capturedAt) : 0;
  const { state } = styleForAge(ageMs);

  return (
    <div className="space-y-3 rounded-lg border bg-muted/30 p-4 text-sm">
      <div className="flex items-center justify-between">
        <span className="font-medium">Session</span>
        {stats.provider && (
          <code className="rounded bg-background px-1.5 py-0.5 text-xs">
            {stats.provider}
          </code>
        )}
      </div>

      <Separator />

      <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
        <Stat label="Frames sent" value={stats.framesSent} />
        <Stat label="Results" value={stats.resultsReceived} />
        <Stat
          label="Last latency"
          value={stats.lastLatencyMs !== null ? `${stats.lastLatencyMs} ms` : "—"}
        />
        <Stat
          label="Average"
          value={stats.avgLatencyMs !== null ? `${stats.avgLatencyMs} ms` : "—"}
        />
      </dl>

      {isLive && result && (
        <>
          <Separator />
          <div className="flex items-center justify-between text-xs">
            <span className="text-muted-foreground">Box age</span>
            <span
              className={cn(
                "flex items-center gap-1.5 font-medium tabular-nums",
                state === "fresh" && "text-green-600 dark:text-green-500",
                state === "aging" && "text-green-700/70 dark:text-green-500/70",
                state === "stale" && "text-amber-600 dark:text-amber-500",
              )}
            >
              <span
                className={cn(
                  "size-1.5 rounded-full",
                  state === "fresh" && "animate-pulse bg-green-500",
                  state === "aging" && "bg-green-600/60",
                  state === "stale" && "bg-amber-500",
                )}
              />
              {(ageMs / 1000).toFixed(1)}s
            </span>
          </div>
          {state === "stale" && (
            <p className="text-xs text-muted-foreground">
              Boxes are older than the scene — treat their position as approximate.
            </p>
          )}
        </>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="space-y-0.5">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="font-medium tabular-nums">{value}</dd>
    </div>
  );
}
