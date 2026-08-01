import { z } from "zod";

/**
 * Live-detection WebSocket protocol.
 *
 * ⚠️ Yeh `vision-service/app/schemas/stream.py` ka EXACT mirror hai. Ek taraf
 * field badlo to doosri taraf bhi badalna zaroori hai.
 *
 * REST endpoints ke types OpenAPI se auto-generate hote hain
 * (`src/lib/api/vision-schema.d.ts`), lekin WebSocket messages OpenAPI spec
 * mein nahi aate — isliye yeh handwritten hai. Hum inhein zod se RUNTIME par
 * parse karte hain, sirf TypeScript types nahi banate: server ka message
 * network se aata hai, us par blind bharosa karna galat hai. Ek malformed
 * message pure UI ko crash karne ke bajaye ek handled error banta hai.
 */

// =====================================================
// Shared
// =====================================================
export const detectionSchema = z.object({
  label: z.string(),
  confidence: z.number(),
  /** [x1, y1, x2, y2] — absolute pixel coords in the SENT frame's space. */
  box: z.tuple([z.number(), z.number(), z.number(), z.number()]),
});

export const imageSizeSchema = z.object({
  width: z.number().int(),
  height: z.number().int(),
});

export type Detection = z.infer<typeof detectionSchema>;
export type ImageSize = z.infer<typeof imageSizeSchema>;

// =====================================================
// Server → Client
// =====================================================
const sessionReadySchema = z.object({
  type: z.literal("session_ready"),
  session_id: z.string(),
  provider: z.string(),
  min_interval_ms: z.number().int(),
  max_frame_dimension: z.number().int(),
});

/** "Main free hoon — ABHI ka frame bhejo." Pull-based pacing ka core. */
const requestFrameSchema = z.object({
  type: z.literal("request_frame"),
});

const detectionsSchema = z.object({
  type: z.literal("detections"),
  frame_id: z.number().int(),
  detections: z.array(detectionSchema),
  count: z.number().int(),
  provider: z.string(),
  image_size: imageSizeSchema,
  latency_ms: z.number().int(),
  captured_at: z.number().int().nullable().optional(),
});

const streamErrorSchema = z.object({
  type: z.literal("error"),
  error: z.string(),
  fatal: z.boolean().default(false),
  frame_id: z.number().int().nullable().optional(),
});

/**
 * Discriminated union — `type` field par switch karne se TypeScript har
 * branch mein sahi payload narrow kar deta hai (exhaustiveness free milti hai).
 */
export const serverMessageSchema = z.discriminatedUnion("type", [
  sessionReadySchema,
  requestFrameSchema,
  detectionsSchema,
  streamErrorSchema,
]);

export type ServerMessage = z.infer<typeof serverMessageSchema>;
export type SessionReadyMessage = z.infer<typeof sessionReadySchema>;
export type DetectionsMessage = z.infer<typeof detectionsSchema>;
export type StreamErrorMessage = z.infer<typeof streamErrorSchema>;

/**
 * Incoming raw WS data ko safely parse karta hai.
 * Kabhi throw nahi karta — caller ko `null` milta hai to woy usay ek normal
 * error state ki tarah handle kar sakta hai.
 */
export function parseServerMessage(raw: unknown): ServerMessage | null {
  if (typeof raw !== "string") return null;

  try {
    const result = serverMessageSchema.safeParse(JSON.parse(raw));
    return result.success ? result.data : null;
  } catch {
    return null; // malformed JSON
  }
}

// =====================================================
// Client → Server
// =====================================================
export type ClientMessage =
  | { type: "configure"; labels: string[]; threshold?: number | null }
  | { type: "frame"; frame_id: number; image: string; captured_at?: number }
  | { type: "stop" };

// =====================================================
// Close codes (vision-service/app/routers/stream.py ke saath match karte hain)
// =====================================================
export const WS_CLOSE = {
  AUTH_FAILED: 4401,
  AT_CAPACITY: 4429,
  IDLE_TIMEOUT: 4408,
} as const;

/** Close code ko user ke parhne layak wajah mein badalta hai. */
export function describeCloseCode(code: number): string {
  switch (code) {
    case WS_CLOSE.AUTH_FAILED:
      return "Authentication failed — the session ticket was rejected.";
    case WS_CLOSE.AT_CAPACITY:
      return "The vision service is at capacity. Try again in a moment.";
    case WS_CLOSE.IDLE_TIMEOUT:
      return "Session timed out after a period of inactivity.";
    case 1000:
      return "Session ended.";
    case 1006:
      return "Connection lost — is the vision service running on port 8001?";
    default:
      return `Connection closed (code ${code}).`;
  }
}
