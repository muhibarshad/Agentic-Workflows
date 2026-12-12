"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { toast } from "sonner";

import { Empty, ErrorNote, Loading, PageHeader, StatusBadge, formatMoney, timeAgo } from "@/components/aos/ui";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { get, post } from "@/lib/aos/client";
import type { Campaign, Page } from "@/lib/aos/types";

type ActionResponse = {
  status: string;
  campaign: Campaign | null;
  approval_id: string | null;
  detail: string | null;
  quality?: { passed?: boolean; issues?: string[] } | null;
};

export function CampaignsView() {
  const qc = useQueryClient();
  const campaigns = useQuery({ queryKey: ["campaigns"], queryFn: () => get<Page<Campaign>>("api/campaigns?limit=100") });
  const generate = useMutation({
    mutationFn: (body: Record<string, unknown>) => post<ActionResponse>("api/campaigns/generate", body),
    onSuccess: (res) => {
      if (res.status === "approval_required") toast.info("Draft needs approval (discount above policy) — see Approvals");
      else if (res.status === "executed") toast.success("Campaign drafted");
      else toast.error(res.detail ?? `Campaign ${res.status}`);
      qc.invalidateQueries({ queryKey: ["campaigns"] });
    },
  });
  const publish = useMutation({
    mutationFn: (id: string) => post<ActionResponse>(`api/campaigns/${id}/publish`),
    onSuccess: (res) => {
      toast[res.status === "approval_required" ? "info" : "success"](
        res.status === "approval_required" ? "Publishing requires approval — queued" : `Publish: ${res.status}`,
      );
      qc.invalidateQueries({ queryKey: ["campaigns"] });
      qc.invalidateQueries({ queryKey: ["approvals"] });
    },
    onError: (e) => toast.error(e.message),
  });

  function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const f = Object.fromEntries(new FormData(event.currentTarget));
    const channels = String(f.channels || "")
      .split(",")
      .map((c) => c.trim().toLowerCase())
      .filter(Boolean);
    generate.mutate({
      target_segment: f.segment || null,
      channels,
      budget: Number(f.budget || 0),
      location: f.location || null,
      duration_days: f.duration ? Number(f.duration) : 14,
      discount_percent: f.discount ? Number(f.discount) : null,
    });
  }

  return (
    <div>
      <PageHeader title="Campaigns" description="The marketing agent drafts campaigns from your catalog and segments; publishing always goes through approval." />
      <Card className="mb-6">
        <CardHeader>
          <CardTitle>Generate a campaign</CardTitle>
          <CardDescription>Quality-checked for forbidden claims, brand tone and discount policy before it is saved.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={onSubmit} className="grid gap-3 md:grid-cols-7">
            <div className="grid gap-1"><Label htmlFor="segment">Segment</Label><Input id="segment" name="segment" placeholder="Young Professionals" /></div>
            <div className="grid gap-1"><Label htmlFor="channels">Channels</Label><Input id="channels" name="channels" placeholder="instagram, whatsapp" /></div>
            <div className="grid gap-1"><Label htmlFor="budget">Budget</Label><Input id="budget" name="budget" type="number" min="0" required /></div>
            <div className="grid gap-1"><Label htmlFor="location">Location</Label><Input id="location" name="location" placeholder="Lahore" /></div>
            <div className="grid gap-1"><Label htmlFor="duration">Days</Label><Input id="duration" name="duration" type="number" min="1" defaultValue={14} /></div>
            <div className="grid gap-1"><Label htmlFor="discount">Discount %</Label><Input id="discount" name="discount" type="number" min="0" max="100" defaultValue={0} /></div>
            <div className="md:col-span-7">
              <Button type="submit" disabled={generate.isPending}><Sparkles className="size-4" /> {generate.isPending ? "Drafting…" : "Generate draft"}</Button>
              {generate.error && <span className="ml-3 text-sm text-destructive">{generate.error.message}</span>}
            </div>
          </form>
        </CardContent>
      </Card>

      {campaigns.isLoading && <Loading />}
      {campaigns.error && <ErrorNote error={campaigns.error} />}
      {campaigns.data?.items.length === 0 && <Empty>No campaigns yet.</Empty>}
      <div className="grid gap-4 md:grid-cols-2">
        {campaigns.data?.items.map((c) => {
          const content = Object.entries(c.content ?? {}).filter(
            (entry): entry is [string, string] => typeof entry[1] === "string" && entry[1].length > 0,
          );
          return (
            <Card key={c.id}>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <CardTitle className="flex-1">{c.name}</CardTitle>
                  <StatusBadge value={c.status} />
                </div>
                <CardDescription>
                  {formatMoney(c.budget, c.currency)} · {Number(c.discount_percent)}% off · {c.channels.join(", ") || "no channels"}
                  {c.target_location ? ` · ${c.target_location}` : ""} · {timeAgo(c.created_at)}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                {content.map(([channel, text]) => (
                  <div key={channel}>
                    <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                      {channel.replaceAll("_", " ")}
                    </p>
                    <p className="whitespace-pre-line">{text}</p>
                  </div>
                ))}
                {c.status === "draft" && (
                  <Button size="sm" variant="outline" onClick={() => publish.mutate(c.id)} disabled={publish.isPending}>
                    Request publish
                  </Button>
                )}
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
