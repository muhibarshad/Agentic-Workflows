"use client";

import { ArrowDown, GitBranch } from "lucide-react";

import { cn } from "@/lib/utils";

type Graph = {
  entry: string;
  nodes: string[];
  edges: { from: string; to: string; condition?: string }[];
};

/**
 * Lightweight workflow visualizer: nodes in topological-ish order from the
 * entry, conditional branches listed under their node. Nodes the run has
 * executed are highlighted; the current node pulses.
 */
export function WorkflowGraph({
  graph,
  visited = [],
  current,
}: {
  graph: Graph;
  visited?: string[];
  current?: string | null;
}) {
  const order: string[] = [];
  const queue = [graph.entry];
  while (queue.length) {
    const n = queue.shift()!;
    if (!n || order.includes(n) || n === "__end__" || n === "END") continue;
    order.push(n);
    graph.edges.filter((e) => e.from === n).forEach((e) => queue.push(e.to));
  }
  graph.nodes.forEach((n) => !order.includes(n) && order.push(n));
  const done = new Set(visited);

  return (
    <ol className="space-y-1">
      {order.map((node, i) => {
        const out = graph.edges.filter((e) => e.from === node);
        const branches = out.filter((e) => e.condition);
        return (
          <li key={node}>
            <div
              className={cn(
                "flex items-center gap-2 rounded-md border px-3 py-1.5 font-mono text-xs",
                done.has(node) && "border-emerald-500/40 bg-emerald-500/10",
                current === node && "animate-pulse border-amber-500/60 bg-amber-500/10",
              )}
            >
              <span className="text-muted-foreground">{i + 1}.</span> {node}
            </div>
            {branches.length > 0 && (
              <div className="my-1 ml-4 space-y-0.5 text-xs text-muted-foreground">
                {branches.map((b) => (
                  <div key={`${b.condition}-${b.to}`} className="flex items-center gap-1">
                    <GitBranch className="size-3" /> if <code>{b.condition}</code> → <code>{b.to}</code>
                  </div>
                ))}
              </div>
            )}
            {i < order.length - 1 && branches.length === 0 && (
              <ArrowDown className="mx-4 my-0.5 size-3 text-muted-foreground" />
            )}
          </li>
        );
      })}
    </ol>
  );
}
