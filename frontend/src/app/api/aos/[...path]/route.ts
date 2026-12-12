import { cookies } from "next/headers";
import type { NextRequest } from "next/server";

import { ACCESS_COOKIE, aosEnv, refreshSession } from "@/lib/aos/server";

/**
 * Catch-all BFF proxy: /api/aos/<path> -> FastAPI /<path>.
 *
 * Only `api/*` and `mcp/*` upstream paths are allowed so this can never be
 * turned into an open proxy. On a 401 we rotate the refresh token once and
 * retry; if that fails the browser gets a 401 and redirects to /login.
 */

const ALLOWED_PREFIXES = ["api/", "mcp/"];
const FORWARD_HEADERS = ["content-type", "accept", "x-agent-name"];

async function forward(request: NextRequest, path: string[], token?: string) {
  const target = path.join("/");
  const url = `${aosEnv().AETHEROS_API_URL}/${target}${request.nextUrl.search}`;
  const headers = new Headers();
  for (const name of FORWARD_HEADERS) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const hasBody = !["GET", "HEAD"].includes(request.method);
  return fetch(url, {
    method: request.method,
    headers,
    body: hasBody ? await request.clone().arrayBuffer() : undefined,
    cache: "no-store",
    signal: AbortSignal.timeout(60_000),
  });
}

async function handler(
  request: NextRequest,
  ctx: { params: Promise<{ path: string[] }> },
) {
  const { path } = await ctx.params;
  const target = path.join("/");
  if (!ALLOWED_PREFIXES.some((p) => target.startsWith(p)) || target.includes("..")) {
    return Response.json({ error: "Not allowed" }, { status: 404 });
  }

  const jar = await cookies();
  let token = jar.get(ACCESS_COOKIE)?.value;
  if (!token) token = (await refreshSession()) ?? undefined;
  if (!token) {
    return Response.json({ error: "Not signed in" }, { status: 401 });
  }

  let upstream: Response;
  try {
    upstream = await forward(request, path, token);
    if (upstream.status === 401) {
      const fresh = await refreshSession();
      if (!fresh) {
        return Response.json({ error: "Session expired" }, { status: 401 });
      }
      upstream = await forward(request, path, fresh);
    }
  } catch (error) {
    console.error("[aos proxy] upstream unreachable:", error);
    return Response.json(
      { error: "AetherOS API is unreachable. Is it running on port 8000? (make server)" },
      { status: 503 },
    );
  }

  const body = upstream.status === 204 ? null : await upstream.arrayBuffer();
  return new Response(body, {
    status: upstream.status,
    headers: {
      "Content-Type": upstream.headers.get("content-type") ?? "application/json",
      "Cache-Control": "no-store",
    },
  });
}

export {
  handler as GET,
  handler as POST,
  handler as PUT,
  handler as PATCH,
  handler as DELETE,
};
