import { serverEnv } from "@/lib/env";

/**
 * Live-detection WebSocket ke liye short-lived ticket mint karta hai.
 *
 * YEH ROUTE KYUN EXIST KARTA HAI:
 * Browser ka WebSocket API custom headers set nahi kar sakta, isliye
 * `X-API-Key` waala normal auth WS par kaam nahi karta. Aur `VISION_API_KEY`
 * ko client bundle mein bhejna to bilkul galat hai — woh public ho jati.
 *
 * To yeh route SERVER par chalta hai (secret yahin rehta hai), vision-service
 * se ek 60-second signed ticket leta hai, aur sirf woh ticket browser ko deta
 * hai. Browser phir `ws://…/stream?ticket=…` se connect karta hai.
 *
 * Signing/verification ka logic sirf Python side (`core/security.py`) mein hai
 * — hum yahan HMAC dobara implement NAHI karte, warna dono kabhi out-of-sync
 * ho sakte the.
 */

// NOTE: runtime/dynamic config yahan jaan-boojh kar nahi hai —
// Node.js runtime default hai (jo humein chahiye, kyunke yeh ek internal
// service se baat karta hai), aur POST handlers kabhi prerender nahi hote,
// isliye `force-dynamic` bemaani hoti. Upstream fetch par `no-store` hai.

export async function POST() {
  let env;
  try {
    env = serverEnv();
  } catch (error) {
    // Misconfiguration — server ki galti, isliye 500 aur logs mein detail.
    console.error("[vision/ticket] invalid environment:", error);
    return Response.json(
      { error: "Vision service is not configured on the server." },
      { status: 500 },
    );
  }

  try {
    const upstream = await fetch(
      `${env.VISION_SERVICE_URL}/api/vision/stream/ticket`,
      {
        method: "POST",
        headers: { "X-API-Key": env.VISION_API_KEY },
        cache: "no-store",
        // Vision-service local/internal hai — agar 5s mein jawab na de to
        // woh down hai; user ko hang karane se behtar hai jaldi batana.
        signal: AbortSignal.timeout(5_000),
      },
    );

    if (!upstream.ok) {
      const detail = await upstream.text().catch(() => "");
      console.error(
        `[vision/ticket] upstream ${upstream.status}: ${detail.slice(0, 200)}`,
      );
      // Upstream ka status client ko as-is nahi dete — 401 ka matlab yahan
      // "server ki key galat hai", user ki nahi. 502 zyada sach hai.
      return Response.json(
        { error: "Could not obtain a session ticket from the vision service." },
        { status: 502 },
      );
    }

    // Response mein sirf ticket + expiry hai; koi secret nahi.
    return Response.json(await upstream.json(), {
      headers: { "Cache-Control": "no-store" },
    });
  } catch (error) {
    console.error("[vision/ticket] unreachable:", error);
    return Response.json(
      {
        error:
          "Vision service is unreachable. Is it running on port 8001? (make vision)",
      },
      { status: 503 },
    );
  }
}
