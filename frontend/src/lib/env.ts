import { z } from "zod";

/**
 * Validated environment configuration.
 *
 * Env vars ko poori app mein `process.env.FOO!` likh ke bikharne dene ke bajaye
 * yahan ek jagah parse karte hain. Fail-fast: agar koi var missing/galat hai to
 * app BOOT pe crash hoti hai, na ke aadhi raat ko kisi random request par.
 *
 * Server aur client schemas jaan-boojh kar ALAG hain — yehi woh boundary hai jo
 * secrets ko browser bundle mein jane se rokti hai.
 */

// =====================================================
// Server-only — in mein secrets hain
// =====================================================
const serverSchema = z.object({
  /** Vision-service ka internal base URL (server-to-server). */
  VISION_SERVICE_URL: z.url().default("http://localhost:8001"),
  /**
   * Shared secret. Yeh KABHI browser tak nahi jana chahiye — isi liye iske
   * naam mein `NEXT_PUBLIC_` prefix nahi hai (Next.js sirf usi prefix wale
   * vars ko client bundle mein inline karta hai).
   */
  VISION_API_KEY: z.string().min(1, "VISION_API_KEY is required"),
});

// =====================================================
// Client-safe — yeh browser bundle mein inline ho jate hain
// =====================================================
const clientSchema = z.object({
  /** Browser se WebSocket connect karne ka URL (ws:// ya wss://). */
  NEXT_PUBLIC_VISION_WS_URL: z
    .string()
    .refine((value) => value.startsWith("ws://") || value.startsWith("wss://"), {
      message: "NEXT_PUBLIC_VISION_WS_URL must start with ws:// or wss://",
    })
    .default("ws://localhost:8001"),
});

/**
 * Server env — SIRF server components / route handlers se call karo.
 * Client component se call hua to yeh jaan-boojh kar throw karta hai, taake
 * ek galat import chup-chaap secret leak na kar de.
 */
export function serverEnv() {
  if (typeof window !== "undefined") {
    throw new Error("serverEnv() must never be called from the browser");
  }

  const parsed = serverSchema.safeParse(process.env);
  if (!parsed.success) {
    throw new Error(
      `Invalid server environment:\n${z.prettifyError(parsed.error)}`,
    );
  }
  return parsed.data;
}

/**
 * Client env. NOTE: `process.env.X` ko yahan LITERAL likhna zaroori hai —
 * Next.js build-time par string replacement karta hai, isliye dynamic access
 * (`process.env[key]`) client par kaam nahi karti.
 */
export const clientEnv = clientSchema.parse({
  NEXT_PUBLIC_VISION_WS_URL: process.env.NEXT_PUBLIC_VISION_WS_URL,
});
