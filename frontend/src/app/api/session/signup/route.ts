import { aosEnv, storeTokens } from "@/lib/aos/server";

/** Sign up, then create the user's workspace in one step. */
export async function POST(request: Request) {
  const body = await request.json().catch(() => null);
  if (!body?.email || !body?.password || !body?.full_name || !body?.business_name) {
    return Response.json({ error: "All fields are required" }, { status: 400 });
  }
  const api = aosEnv().AETHEROS_API_URL;
  try {
    const signup = await fetch(`${api}/api/auth/signup`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        full_name: body.full_name,
        email: body.email,
        password: body.password,
      }),
      cache: "no-store",
      signal: AbortSignal.timeout(10_000),
    });
    const tokens = await signup.json().catch(() => ({}));
    if (!signup.ok) {
      const detail = Array.isArray(tokens.detail) ? tokens.detail[0]?.msg : tokens.detail;
      return Response.json(
        { error: tokens.error ?? detail ?? "Signup failed" },
        { status: signup.status },
      );
    }
    await storeTokens(tokens);
    const ws = await fetch(`${api}/api/workspaces`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${tokens.access_token}`,
      },
      body: JSON.stringify({ name: body.business_name }),
      cache: "no-store",
    });
    if (!ws.ok) {
      const data = await ws.json().catch(() => ({}));
      return Response.json(
        { error: data.error ?? "Account created, but the workspace could not be created" },
        { status: ws.status },
      );
    }
    return Response.json({ ok: true });
  } catch {
    return Response.json({ error: "AetherOS API is unreachable" }, { status: 503 });
  }
}
