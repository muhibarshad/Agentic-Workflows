import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

/**
 * Optimistic auth gate (Next 16 "proxy", formerly middleware).
 * Only checks that a session cookie exists — the real authorization happens
 * in FastAPI on every request. Vision routes keep their own flow.
 */
const PUBLIC = ["/login"];

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  if (PUBLIC.some((p) => pathname.startsWith(p))) return NextResponse.next();
  const hasSession =
    request.cookies.has("aos_rt") || request.cookies.has("aos_at");
  if (!hasSession) {
    const url = new URL("/login", request.url);
    url.searchParams.set("next", pathname);
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = {
  matcher: [
    "/",
    "/(overview|command|workflows|approvals|catalog|leads|campaigns|support|onboarding|governance|settings)/:path*",
    "/(overview|command|workflows|approvals|catalog|leads|campaigns|support|onboarding|governance|settings)",
  ],
};
