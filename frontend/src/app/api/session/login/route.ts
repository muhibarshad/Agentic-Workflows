import { aosEnv, storeTokens } from "@/lib/aos/server";

/** Email/password login → httpOnly session cookies. */
export async function POST(request: Request) {
  const body = await request.json().catch(() => null);
  if (!body?.email || !body?.password) {
    return Response.json({ error: "Email and password are required" }, { status: 400 });
  }
  try {
    const upstream = await fetch(`${aosEnv().AETHEROS_API_URL}/api/auth/login`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        // let the API's per-IP login throttle see the real client
        "X-Forwarded-For": request.headers.get("x-forwarded-for") ?? "",
      },
      body: JSON.stringify({ email: body.email, password: body.password }),
      cache: "no-store",
      signal: AbortSignal.timeout(10_000),
    });
    const data = await upstream.json().catch(() => ({}));
    if (!upstream.ok) {
      return Response.json(
        { error: data.error ?? data.detail ?? "Login failed" },
        { status: upstream.status },
      );
    }
    await storeTokens(data);
    return Response.json({ user: data.user });
  } catch {
    return Response.json({ error: "AetherOS API is unreachable" }, { status: 503 });
  }
}
