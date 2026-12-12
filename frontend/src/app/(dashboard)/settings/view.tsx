"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, KeyRound, RotateCw, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorNote, Loading, NativeSelect, PageHeader, StatusBadge, Table, Td, timeAgo } from "@/components/aos/ui";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { del, get, post } from "@/lib/aos/client";

type Member = { id: string; full_name: string; email: string; role: string | null; is_active: boolean };
type ApiKey = { id: string; name: string; prefix: string; scopes: string[]; revoked: boolean; last_used_at: string | null; created_at: string };
type ExternalAgent = { id: string; name: string; base_url: string; skills: string[]; trusted: boolean };

const SCOPES = ["tools:read", "tools:write", "tools:execute", "a2a"];

export function SettingsView() {
  return (
    <div className="space-y-8">
      <PageHeader title="Settings" description="Team access, API keys for MCP/A2A clients, and external agents." />
      <Members />
      <ApiKeys />
      <ExternalAgents />
    </div>
  );
}

function Members() {
  const qc = useQueryClient();
  const members = useQuery({ queryKey: ["members"], queryFn: () => get<Member[]>("api/workspace/members") });
  const invite = useMutation({
    mutationFn: (body: { email: string; role: string }) => post<Member>("api/workspace/members", body),
    onSuccess: () => {
      toast.success("Member added");
      qc.invalidateQueries({ queryKey: ["members"] });
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) => del(`api/workspace/members/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["members"] }),
    onError: (e) => toast.error(e.message),
  });
  return (
    <Card>
      <CardHeader>
        <CardTitle>Team</CardTitle>
        <CardDescription>Owners/admins approve risky actions; members can work but not approve.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <form
          className="flex flex-wrap gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            invite.mutate({ email: String(f.get("email")), role: String(f.get("role")) });
          }}
        >
          <Input name="email" type="email" placeholder="teammate@company.com (must have signed up)" className="max-w-sm" required />
          <NativeSelect name="role" defaultValue="member" aria-label="Role">
            <option value="member">Member</option>
            <option value="admin">Admin</option>
          </NativeSelect>
          <Button type="submit" disabled={invite.isPending}>Add</Button>
          {invite.error && <span className="text-sm text-destructive">{invite.error.message}</span>}
        </form>
        {members.isLoading && <Loading />}
        {members.error && <ErrorNote error={members.error} />}
        {members.data && (
          <Table head={["Name", "Email", "Role", ""]}>
            {members.data.map((m) => (
              <tr key={m.id}>
                <Td>{m.full_name}</Td>
                <Td>{m.email}</Td>
                <Td><StatusBadge value={m.role} /></Td>
                <Td className="text-right">
                  {m.role !== "owner" && (
                    <Button size="icon-sm" variant="ghost" aria-label="Remove" onClick={() => remove.mutate(m.id)}>
                      <Trash2 className="size-3" />
                    </Button>
                  )}
                </Td>
              </tr>
            ))}
          </Table>
        )}
      </CardContent>
    </Card>
  );
}

function ApiKeys() {
  const qc = useQueryClient();
  const [secret, setSecret] = useState<string | null>(null);
  const [scopes, setScopes] = useState<string[]>(["tools:read"]);
  const keys = useQuery({ queryKey: ["api-keys"], queryFn: () => get<ApiKey[]>("api/workspace/api-keys") });
  const onCreated = (k: ApiKey & { key: string }) => {
    setSecret(k.key);
    qc.invalidateQueries({ queryKey: ["api-keys"] });
  };
  const create = useMutation({
    mutationFn: (name: string) => post<ApiKey & { key: string }>("api/workspace/api-keys", { name, scopes }),
    onSuccess: onCreated,
  });
  const rotate = useMutation({
    mutationFn: (id: string) => post<ApiKey & { key: string }>(`api/workspace/api-keys/${id}/rotate`),
    onSuccess: onCreated,
  });
  const revoke = useMutation({
    mutationFn: (id: string) => del(`api/workspace/api-keys/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["api-keys"] }),
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><KeyRound className="size-4" /> API keys</CardTitle>
        <CardDescription>
          For MCP clients (<code>POST /mcp/business-data</code> with <code>X-API-Key</code>) and inbound A2A. Keys are hashed — the secret is shown once.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <form
          className="flex flex-wrap items-center gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            create.mutate(String(new FormData(e.currentTarget).get("name")));
          }}
        >
          <Input name="name" placeholder="Key name" className="max-w-xs" required minLength={2} />
          {SCOPES.map((s) => (
            <label key={s} className="flex items-center gap-1 text-sm">
              <input
                type="checkbox"
                checked={scopes.includes(s)}
                onChange={(e) => setScopes(e.target.checked ? [...scopes, s] : scopes.filter((x) => x !== s))}
              />
              <code className="text-xs">{s}</code>
            </label>
          ))}
          <Button type="submit" disabled={create.isPending || scopes.length === 0}>Create key</Button>
        </form>
        {create.error && <ErrorNote error={create.error} />}
        {secret && (
          <div className="flex items-center gap-2 rounded-md border border-amber-500/40 bg-amber-500/5 p-3 text-sm">
            <code className="flex-1 break-all">{secret}</code>
            <Button
              size="sm"
              variant="outline"
              onClick={() => navigator.clipboard.writeText(secret).then(() => toast.success("Copied"))}
            >
              <Copy className="size-3" /> Copy
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setSecret(null)}>Done</Button>
          </div>
        )}
        {keys.data && (
          <Table head={["Name", "Prefix", "Scopes", "Last used", "Status", ""]}>
            {keys.data.map((k) => (
              <tr key={k.id}>
                <Td>{k.name}</Td>
                <Td className="font-mono text-xs">aos_{k.prefix}_…</Td>
                <Td className="text-xs">{k.scopes.join(", ")}</Td>
                <Td className="text-muted-foreground">{k.last_used_at ? timeAgo(k.last_used_at) : "never"}</Td>
                <Td><StatusBadge value={k.revoked ? "revoked" : "active"} /></Td>
                <Td className="whitespace-nowrap text-right">
                  {!k.revoked && (
                    <>
                      <Button size="icon-sm" variant="ghost" aria-label="Rotate" onClick={() => rotate.mutate(k.id)}>
                        <RotateCw className="size-3" />
                      </Button>
                      <Button size="icon-sm" variant="ghost" aria-label="Revoke" onClick={() => revoke.mutate(k.id)}>
                        <Trash2 className="size-3" />
                      </Button>
                    </>
                  )}
                </Td>
              </tr>
            ))}
          </Table>
        )}
      </CardContent>
    </Card>
  );
}

function ExternalAgents() {
  const qc = useQueryClient();
  const agents = useQuery({ queryKey: ["a2a-agents"], queryFn: () => get<ExternalAgent[]>("api/a2a/agents") });
  const register = useMutation({
    mutationFn: (body: { base_url: string; api_key: string | null }) => post<ExternalAgent>("api/a2a/agents", body),
    onSuccess: (a) => {
      toast.success(`Registered ${a.name}`);
      qc.invalidateQueries({ queryKey: ["a2a-agents"] });
    },
  });
  const test = useMutation({
    mutationFn: (id: string) => post<{ ok: boolean; error?: string }>(`api/a2a/agents/${id}/test`),
    onSuccess: (r) => (r.ok ? toast.success("Agent responded") : toast.error(r.error ?? "Agent failed")),
  });
  const remove = useMutation({
    mutationFn: (id: string) => del(`api/a2a/agents/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["a2a-agents"] }),
  });
  return (
    <Card>
      <CardHeader>
        <CardTitle>External agents (A2A)</CardTitle>
        <CardDescription>
          Register an A2A agent by URL — its agent card is fetched and validated. Try <code>make a2a-agent</code> then <code>http://localhost:8010</code>.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <form
          className="flex flex-wrap gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            register.mutate({ base_url: String(f.get("base_url")), api_key: String(f.get("api_key") || "") || null });
          }}
        >
          <Input name="base_url" type="url" placeholder="http://localhost:8010" className="max-w-xs" required />
          <Input name="api_key" type="password" placeholder="Agent API key" className="max-w-xs" />
          <Button type="submit" disabled={register.isPending}>Register</Button>
          {register.error && <span className="text-sm text-destructive">{register.error.message}</span>}
        </form>
        {agents.data && agents.data.length > 0 && (
          <Table head={["Agent", "URL", "Skills", ""]}>
            {agents.data.map((a) => (
              <tr key={a.id}>
                <Td className="font-medium">{a.name}</Td>
                <Td className="font-mono text-xs">{a.base_url}</Td>
                <Td className="text-xs">{a.skills.join(", ")}</Td>
                <Td className="whitespace-nowrap text-right">
                  <Button size="sm" variant="outline" onClick={() => test.mutate(a.id)} disabled={test.isPending}>Test</Button>
                  <Button size="icon-sm" variant="ghost" aria-label="Remove" onClick={() => remove.mutate(a.id)}>
                    <Trash2 className="size-3" />
                  </Button>
                </Td>
              </tr>
            ))}
          </Table>
        )}
      </CardContent>
    </Card>
  );
}
