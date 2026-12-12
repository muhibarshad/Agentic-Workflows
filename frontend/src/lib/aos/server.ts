import { cookies } from "next/headers";
import { z } from "zod";

/**
 * AetherOS backend-for-frontend (BFF) helpers — SERVER ONLY.
 *
 * Tokens live in httpOnly cookies: browser JavaScript can never read them, so
 * an XSS bug cannot exfiltrate a session. Every browser call goes through
 * `/api/aos/*`, which attaches the bearer token server-side and transparently
 * rotates the refresh token when the access token expires.
 */

const schema = z.object({
  AETHEROS_API_URL: z.url().default("http://localhost:8000"),
});

export function aosEnv() {
  const parsed = schema.safeParse(process.env);
  if (!parsed.success) {
    throw new Error(`Invalid AetherOS env:\n${z.prettifyError(parsed.error)}`);
  }
  return parsed.data;
}

export const ACCESS_COOKIE = "aos_at";
export const REFRESH_COOKIE = "aos_rt";

const secure = process.env.NODE_ENV === "production";

export type TokenPayload = {
  access_token: string;
  refresh_token?: string | null;
};

export async function storeTokens(tokens: TokenPayload) {
  const jar = await cookies();
  jar.set(ACCESS_COOKIE, tokens.access_token, {
    httpOnly: true,
    sameSite: "lax",
    secure,
    path: "/",
    maxAge: 60 * 30,
  });
  if (tokens.refresh_token) {
    jar.set(REFRESH_COOKIE, tokens.refresh_token, {
      httpOnly: true,
      sameSite: "lax",
      secure,
      path: "/",
      maxAge: 60 * 60 * 24 * 7,
    });
  }
}

export async function clearTokens() {
  const jar = await cookies();
  jar.delete(ACCESS_COOKIE);
  jar.delete(REFRESH_COOKIE);
}

/** Rotate the refresh token. Returns the new access token or null. */
export async function refreshSession(): Promise<string | null> {
  const jar = await cookies();
  const refresh = jar.get(REFRESH_COOKIE)?.value;
  if (!refresh) return null;
  const res = await fetch(`${aosEnv().AETHEROS_API_URL}/api/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
    cache: "no-store",
    signal: AbortSignal.timeout(10_000),
  });
  if (!res.ok) {
    await clearTokens();
    return null;
  }
  const tokens = (await res.json()) as TokenPayload;
  await storeTokens(tokens);
  return tokens.access_token;
}
