import { cookies } from "next/headers";

import { REFRESH_COOKIE, aosEnv, clearTokens } from "@/lib/aos/server";

/** Revoke the refresh-token family server-side, then drop the cookies. */
export async function POST() {
  const refresh = (await cookies()).get(REFRESH_COOKIE)?.value;
  if (refresh) {
    await fetch(`${aosEnv().AETHEROS_API_URL}/api/auth/logout`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh }),
      cache: "no-store",
      signal: AbortSignal.timeout(5_000),
    }).catch(() => undefined);
  }
  await clearTokens();
  return Response.json({ ok: true });
}
