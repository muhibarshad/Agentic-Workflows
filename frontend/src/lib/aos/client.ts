"use client";

/**
 * Browser-side AetherOS API client. Calls go to the same-origin BFF proxy
 * (`/api/aos/*`) — the browser never sees a token.
 */

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

function messageFrom(data: unknown, fallback: string): string {
  if (data && typeof data === "object") {
    const d = data as Record<string, unknown>;
    if (typeof d.error === "string") return d.error;
    if (typeof d.detail === "string") return d.detail;
    if (Array.isArray(d.detail) && d.detail[0]?.msg) {
      const first = d.detail[0] as { msg: string; loc?: string[] };
      return `${first.loc?.slice(1).join(".") ?? ""} ${first.msg}`.trim();
    }
  }
  return fallback;
}

export async function aos<T = unknown>(
  path: string,
  init: Omit<RequestInit, "body"> & { body?: unknown } = {},
): Promise<T> {
  const { body, headers, ...rest } = init;
  const res = await fetch(`/api/aos/${path.replace(/^\//, "")}`, {
    ...rest,
    headers: { "Content-Type": "application/json", ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (res.status === 401 && typeof window !== "undefined") {
    window.location.href = `/login?next=${encodeURIComponent(window.location.pathname)}`;
    throw new ApiError("Not signed in", 401);
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(messageFrom(data, res.statusText), res.status);
  return data as T;
}

export const get = <T>(path: string) => aos<T>(path);
export const post = <T>(path: string, body?: unknown) =>
  aos<T>(path, { method: "POST", body: body ?? {} });
export const put = <T>(path: string, body: unknown) => aos<T>(path, { method: "PUT", body });
export const patch = <T>(path: string, body: unknown) =>
  aos<T>(path, { method: "PATCH", body });
export const del = <T>(path: string) => aos<T>(path, { method: "DELETE" });
