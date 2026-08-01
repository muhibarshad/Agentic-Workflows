# Live Detection — File-by-File Walkthrough (Git Changes)

Yeh document **git mein jo bhi changes hain** unhein **1-by-1** samjhata hai — staged + untracked, kuch miss nahi.

Padhne ka tareeqa (vision `CONCEPTS.md` jaisa):

1. Pehle **bada picture** (neeche Section 0).
2. Phir **har file ek step** — role → key symbols → flow mein connection → “kya samajhna zaroori”.
3. Aakhri mein **end-to-end sequence**.

**Git snapshot (is doc ke time):**

| Status | Kahan |
|--------|--------|
| **Staged (`M` / `A`)** | `vision-service/` — 11 files (~1169 lines) |
| **Untracked (`??`)** | `frontend/` — poora Next.js app |
| **Local only (gitignore)** | `frontend/.env.example`, `frontend/.env.local` — disk par hain, git mein nahi |

> Frontend ke concepts ka deep dive: `frontend/src/features/vision/CONCEPTS.md`  
> Yeh file usse **zyada wide** hai — backend + frontend **har file** cover.

---

## 0. Seedha jawab: yeh poora change set kya hai?

Hum ne **live camera object detection** end-to-end banaya:

```
Browser (Next.js :3000)
   │  1. webcam + labels UI
   │  2. POST /api/vision/ticket  (server route, API key yahan)
   │  3. WebSocket ?ticket=…
   ▼
Vision service (:8001)
   │  ticket mint/verify (HMAC)
   │  pull-based WS: request_frame → JPEG → detect → boxes
   ▼
Browser canvas overlay (~60fps draw, slow model results)
```

**Do loops (yaad rakh):**

- **RENDER** ~60fps — video + purane boxes fade
- **DETECT** ~slow — server maange tab frame, phir boxes update

---

## Kaise padho (recommended order)

```
PART A — Backend (staged)     PART B — Frontend (untracked)
─────────────────────────     ─────────────────────────────
.env.example                  package.json → tooling
config.py                     env.ts → secrets boundary
security.py                   protocol.ts ↔ schemas/stream.py
schemas/stream.py             ticket route (BFF)
streaming/session.py          capture.ts / draw.ts
routers/stream.py             use-camera / use-detection-socket
main.py                       LiveDetection orchestra
tests + README                page / shell / UI primitives
```

Neeche **har file number** isi learning path pe hai.

---

# PART A — `vision-service/` (STAGED)

Status legend: **`M`** = modified (pehle tha, stream stuff add) · **`A`** = naya file

---

## Step A1 — `vision-service/.env.example` · **M**

**Role:** Env template — live stream ke guardrail knobs yahan se `.env` mein copy hote hain.

**Naya block (samajhna zaroori):**

| Env var | Matlab |
|---------|--------|
| `STREAM_MAX_SESSIONS` | Kitni parallel live sessions (default chhota — GPU quota) |
| `STREAM_MIN_INTERVAL_MS` | Do frames ke beech minimum gap |
| `STREAM_IDLE_TIMEOUT_S` | Itni der client silent → WS band |
| `STREAM_TICKET_TTL_S` | Ticket kitni der valid (≈60s) |
| `STREAM_MAX_FRAME_DIMENSION` | Live frame max side (REST se stricter) |

**Flow:** ops setup → **next** `config.py` inhi ko typed fields banata hai.

**Yaad rakh:** yeh sirf docs/defaults hain. Runtime `Settings` se aata hai. HF ZeroGPU quota ki wajah se defaults conservative hain.

---

## Step A2 — `vision-service/README.md` · **M**

**Role:** Human design doc — pull-based WS, ticket auth, close codes, dual-loop idea.

**Kya padho ismein:**

- Endpoint: `WS /api/vision/stream` + `POST /api/vision/stream/ticket`
- Kyun push mat karo (queue → 40s purane boxes)
- Close codes: `4401` auth · `4429` capacity · `4408` idle

**Flow:** pehle design yahan → code neeche isi ko implement karta hai.

---

## Step A3 — `vision-service/app/config.py` · **M**

**Role:** Typed settings — env → Python fields (`@lru_cache` singleton).

**Key symbols:**

- `Settings` + `get_settings()` / `settings`
- `stream_max_sessions`, `stream_min_interval_ms`, `stream_idle_timeout_s`, `stream_ticket_ttl_s`, `stream_max_frame_dimension`
- `vision_api_key` — ticket HMAC isi se

**Flow:** `.env` → yahan → `security` (TTL/key) + `session` (pace/cap) + `router` (idle).

**Yaad rakh:** code mein `settings.stream_*`; env names `STREAM_*` (aliases).

---

## Step A4 — `vision-service/app/core/security.py` · **M**

**Role:** Auth primitives — REST API key + **WS stream tickets** + session IDs.

**Naye / important symbols:**

| Function | Kaam |
|----------|------|
| `mint_stream_ticket(ttl_s=None)` | `(ticket, expires_at)` |
| `verify_stream_ticket(ticket)` | valid? warna fail |
| `_sign(expires_at)` | HMAC-SHA256 hex |
| `new_session_id()` | URL-safe random id |
| `verify_api_key` | pehle se — ticket HTTP mint pe reuse |

**Ticket format:** `<expiry_unix>.<hex_hmac>`

**Flow:**

```
POST /stream/ticket (X-API-Key) → mint_stream_ticket
WS /stream?ticket=…            → verify_stream_ticket (accept se pehle)
```

**Kyun ticket?** Browser WebSocket par custom header (`X-API-Key`) nahi bhej sakta. Key browser mein daalna = leak. Isliye Next server route ticket mangwati hai; HMAC **sirf yahan** Python mein — frontend dobara sign nahi karta.

**Yaad rakh:** signature pehle verify, expiry baad; `hmac.compare_digest` = constant-time.

---

## Step A5 — `vision-service/app/schemas/stream.py` · **A** (naya)

**Role:** WS protocol ka **single source of truth** — har message ka `type` + fields.

### Client → Server

| type | Fields (short) |
|------|----------------|
| `configure` | `labels` (1–10), optional threshold |
| `frame` | `frame_id`, base64 JPEG, `captured_at` |
| `stop` | session pause / band signal |

### Server → Client

| type | Matlab |
|------|--------|
| `session_ready` | session id, provider, max frame size |
| `request_frame` | “Main free — taza frame bhejo” ← **pull model ka dil** |
| `detections` | boxes + latency + `frame_id` |
| `error` | message; default `fatal=False` (bad frame session nahi maarta) |

**Flow:** README diagram → yahan shapes → router/session use → frontend `protocol.ts` **mirror**.

**Yaad rakh:**

- `frame_id` round-trip = UI jaane “yeh kis frame ka result hai”
- `captured_at` pass-through — age **client clock** se; server-client skew se box age kharab nahi
- Labels zyada = inference slow

---

## Step A6 — `vision-service/app/schemas/__init__.py` · **M**

**Role:** Barrel re-export — stream types bhi `from app.schemas import …` se milen.

**Key:** `ConfigureMessage`, `FrameMessage`, `StopMessage`, `SessionReadyMessage`, `RequestFrameMessage`, `DetectionsMessage`, `StreamErrorMessage` + `__all__` update.

**Flow:** real protocol source `stream.py` hai; yeh sirf convenience.

---

## Step A7 — `vision-service/app/streaming/session.py` · **A** (naya)

**Role:** Per-connection **state machine** + global session cap — WS-agnostic brain.

**Key symbols:**

| Symbol | Kaam |
|--------|------|
| `SessionLimiter` | `acquire()` / `release()` — reject, wait nahi |
| `limiter` | process-wide singleton (`STREAM_MAX_SESSIONS`) |
| `StreamSession` | `configure`, `stop`, `should_request_frame`, `pace`, `handle_frame` |
| state | `labels`, `threshold`, `running`, `busy`, metrics |

**Critical invariants:**

1. **`busy`** — in-flight frame; dusra aaye to **drop** (`None`), queue mat banao.
2. **`should_request_frame`** = `running && labels && !busy`.
3. **`pace()`** = `STREAM_MIN_INTERVAL_MS` floor (tez provider bhi flood na kare).
4. **`finally: busy=False`** — provider fail ke baad jam na ho.
5. Live frame load pe `stream_max_frame_dimension` (REST se alag, stricter).

**Flow:** schemas + `VisionService.detect` → session handle → router reply bhejta hai.

**Tests kyun easy?** Session WebSocket nahi jaanti — pure calls se test hoti hai.

---

## Step A8 — `vision-service/app/streaming/__init__.py` · **A** (naya)

**Role:** Package export — `SessionLimiter`, `StreamSession`, `limiter`.

**Yaad rakh:** thin barrel; logic `session.py` mein. `limiter` module-level = poori process ki capacity.

---

## Step A9 — `vision-service/app/routers/stream.py` · **A** (naya)

**Role:** Transport layer — ticket HTTP + WS accept/auth/capacity/loop.

**Key symbols:**

- `create_stream_ticket` — `POST /api/vision/stream/ticket`
- `stream_detection` — `WS /api/vision/stream`
- `_run_loop`, `_send`, `_reason`
- Close: `4401` auth · `4429` capacity · `4408` idle

**Router kya karta hai / kya nahi:**

| Yahan (transport) | Session mein (brain) |
|-------------------|----------------------|
| ticket verify | labels / busy / pace |
| capacity acquire/release | `handle_frame` → detect |
| accept / close / idle wait | error vs detections shape |
| send/receive JSON | should_request_frame |

**Typical loop:**

```
accept (ticket OK) → limiter.acquire
  → session_ready
  → client: configure
  → request_frame  ←──┐
  → client: frame     │
  → detections        │
  → pace()            │
  → request_frame  ───┘
finally: release + close
```

**Yaad rakh:** auth **accept se pehle**; fail pe bhi coded close taake browser `4401` vs `4429` dekh sake. Recoverable errors = `error` message, connection band nahi.

---

## Step A10 — `vision-service/app/main.py` · **M**

**Role:** FastAPI entry — routers wire-up.

**Change:** `app.include_router(stream.router)` (+ import).

**Yaad rakh:** bina is line ke stream endpoints **dead** hain. Chhoti change, bari importance.

---

## Step A11 — `vision-service/tests/test_stream.py` · **A** (naya)

**Role:** Contract tests — tickets, limiter, session, WS e2e (mocked, no real GPU).

**Test groups:**

1. **Ticket** — roundtrip, expired, tampered, malformed, HTTP 401/200
2. **Limiter** — cap + release never negative
3. **Session** — arm/disarm, detections, busy drop, concurrent one-wins, fail ke baad busy clear, corrupt/oversized
4. **WS e2e** — missing ticket 4401, full cycle, stop, unknown type, mid-session label change

**Full cycle order assert:**

`session_ready` → configure → `request_frame` → frame → `detections` → `request_frame`

**Yaad rakh:** concurrent frames test = “no queue” invariant ka smoking gun.

---

### PART A — ek line

> Env knobs → Settings → HMAC ticket → protocol schemas → SessionLimiter/StreamSession → thin WS router → main wire → tests prove pull model.

```
.env STREAM_* → Settings → mint/verify ticket
                         → WS /stream
                         → StreamSession.handle_frame
                         → VisionService.detect
                         → detections + pace + request_frame
```

---

# PART B — `frontend/` (UNTRACKED)

Poora Next.js 16 app. Neeche **har file** — tooling se le kar canvas tak.

---

## Phase B0 — Tooling / project root

### Step B1 — `frontend/package.json`

**Role:** Dependencies + scripts manifest.

**Scripts:**

| Script | Kaam |
|--------|------|
| `dev` / `build` / `start` | Next app |
| `lint` / `typecheck` | quality |
| `gen:api` | `openapi-typescript` → `vision-schema.d.ts` |

**Stack (relevant):** Next 16, React 19, zod, TanStack Query, next-themes, sonner, shadcn/base-ui, zustand.

**Yaad rakh:** API key dependency mein nahi — secrets server route + env.

---

### Step B2 — `frontend/pnpm-lock.yaml`

**Role:** Exact dependency versions pin (reproducible install).

**Yaad rakh:** hand-edit mat karo; `pnpm install` se update.

---

### Step B3 — `frontend/pnpm-workspace.yaml`

**Role:** pnpm config — kuch native deps (`sharp`, `unrs-resolver`) ignored built deps.

**Yaad rakh:** yeh packages list wala monorepo workspace nahi — build-ignore list hai.

---

### Step B4 — `frontend/tsconfig.json`

**Role:** TypeScript + path alias `@/*` → `./src/*`.

**Yaad rakh:** `strict: true`, `noEmit` — types check, tsc emit nahi. Har `@/lib/…` import yahan se resolve.

---

### Step B5 — `frontend/next.config.ts`

**Role:** Next config (abhi mostly defaults).

**Yaad rakh:** WS rewrite yahan nahi — browser seedha `NEXT_PUBLIC_VISION_WS_URL` par connect. Ticket = Next API route (BFF), proxy rewrite nahi.

---

### Step B6 — `frontend/postcss.config.mjs`

**Role:** PostCSS → `@tailwindcss/postcss` (Tailwind v4).

**Yaad rakh:** alag `tailwind.config.js` nahi — theme `globals.css` ke `@theme` mein.

---

### Step B7 — `frontend/eslint.config.mjs`

**Role:** ESLint flat config — Next core-web-vitals + TypeScript.

**Yaad rakh:** `.next` / `out` / `build` ignore. Vision hooks mein kabhi intentional deps comments milenge.

---

### Step B8 — `frontend/components.json`

**Role:** shadcn CLI config — style `base-nova`, aliases, CSS path.

**Yaad rakh:** `npx shadcn add …` yahan se jaanta hai components kahan likhne hain (`@/components/ui`).

---

### Step B9 — `frontend/.gitignore`

**Role:** Ignore `node_modules`, `.next`, `.env*`, Vercel, `*.tsbuildinfo`, `next-env.d.ts`.

**Yaad rakh:** `.env*` ki wajah se `frontend/.env.example` bhi ignore ho raha hai (thoda aggressive pattern). Secrets commit mat karo.

---

### Step B10 — `frontend/README.md`

**Role:** Default create-next-app getting started.

**Yaad rakh:** architecture ke liye `CONCEPTS.md` / yeh walkthrough zyada useful.

---

### Step B11 — `frontend/AGENTS.md`

**Role:** AI agents ke liye warning — Next 16 docs training data se alag ho sakti hain.

**Yaad rakh:** change se pehle local Next docs / deprecations check.

---

### Step B12 — `frontend/CLAUDE.md`

**Role:** Claude ko `@AGENTS.md` point karta hai.

**Yaad rakh:** rules duplicate mat rakho — single source `AGENTS.md`.

---

### Step B13–B17 — `frontend/public/*.svg`

| File | Role |
|------|------|
| `file.svg` | create-next-app leftover icon |
| `globe.svg` | leftover |
| `next.svg` | Next wordmark |
| `vercel.svg` | Vercel mark |
| `window.svg` | leftover |

**Yaad rakh:** live vision UI inhein use **nahi** karti — lucide icons use hoti hain. Static files `/file.svg` etc. pe serve.

---

## Phase B1 — Secrets, contracts, helpers

### Step B18 — `frontend/src/lib/env.ts`

**Role:** Zod-validated env — **server secrets vs client public** boundary.

| Export | Kya |
|--------|-----|
| `serverEnv()` | `VISION_SERVICE_URL`, `VISION_API_KEY` — browser se call = **throw** |
| `clientEnv` | `NEXT_PUBLIC_VISION_WS_URL` — browser bundle mein safe |

**Flow:** ticket route `serverEnv()` use karti hai; socket hook `clientEnv` se WS URL.

**Yaad rakh:**

- `NEXT_PUBLIC_` prefix ke baghair vars client mein nahi jate
- Client pe `process.env.X` **literal** likhna zaroori (Next build-time replace)
- Fail-fast boot — galat env = crash, random midnight 500 nahi

---

### Step B19 — Local env files (disk par, **git mein nahi**)

| File | Status |
|------|--------|
| `frontend/.env.example` | gitignore (`.env*`) — template |
| `frontend/.env.local` | gitignore — real local secrets |

**Typical values:**

```
VISION_SERVICE_URL=http://localhost:8001
VISION_API_KEY=…same as vision-service…
NEXT_PUBLIC_VISION_WS_URL=ws://localhost:8001
```

**Yaad rakh:** yeh files change set ka hissa hain locally, lekin `git status` untracked mein nahi aati. Setup ke liye zaroori.

---

### Step B20 — `frontend/src/lib/api/vision-schema.d.ts`

**Role:** Auto-generated OpenAPI TypeScript types (REST).

**Key:** `paths` / `components` / `operations` — describe, analyze, detect, **`/api/vision/stream/ticket`**, health.

**Yaad rakh:**

- Hand-edit mat — `pnpm gen:api`
- **WS messages yahan nahi** (OpenAPI mein nahi) — woh `protocol.ts`
- Ticket endpoint comment: browser secret nahi rakhta

---

### Step B21 — `frontend/src/features/vision/lib/protocol.ts`

**Role:** WS message shapes — Python `schemas/stream.py` ka **exact mirror** + zod parse.

**Key exports:**

- `serverMessageSchema`, `parseServerMessage` (throw nahi → `null`)
- `ClientMessage`, `Detection`, `ServerMessage`, `DetectionsMessage`
- `WS_CLOSE`, `describeCloseCode` (`4401` / `4429` …)

**Flow:** har WS JSON yahan validate → malformed message UI crash nahi.

**Yaad rakh:** backend schema badlo to yahan + CONCEPTS sync karo.

---

### Step B22 — `frontend/src/lib/utils.ts`

**Role:** `cn()` — clsx + tailwind-merge.

**Yaad rakh:** shadcn standard; har UI component conditional classes yahan se.

---

## Phase B2 — App shell (URL → live page)

### Step B23 — `frontend/src/app/layout.tsx`

**Role:** Root layout — fonts, metadata, viewport, `<Providers>`.

**Yaad rakh:** server component; client sirf Providers island. `suppressHydrationWarning` on `<html>` for themes.

---

### Step B24 — `frontend/src/app/globals.css`

**Role:** Tailwind + shadcn theme tokens (light/dark OKLCH).

**Yaad rakh:** vision overlay colors (green/amber) canvas pe alag hain — theme tokens se independent.

---

### Step B25 — `frontend/src/app/favicon.ico`

**Role:** Browser tab icon (binary). App Router auto-serve.

---

### Step B26 — `frontend/src/app/page.tsx`

**Role:** `/` → redirect `/vision/live`.

**Yaad rakh:** abhi landing = seedha live detection. Future RAG/agents overview yahan aa sakta hai.

---

### Step B27 — `frontend/src/app/(dashboard)/layout.tsx`

**Role:** Dashboard shell — `AppNav` + max-width main.

**Yaad rakh:** `(dashboard)` **route group** — URL mein nahi dikhta → path `/vision/live`.

---

### Step B28 — `frontend/src/components/providers.tsx`

**Role:** Client providers — QueryClient, ThemeProvider, Tooltip, Toaster.

**Yaad rakh:** `QueryClient` **useState** mein banao (module-level = request leak risk). Toasts detection errors ke liye.

---

### Step B29 — `frontend/src/components/app-nav.tsx`

**Role:** Sticky nav — Vision / Documents / Agents + theme toggle.

**Yaad rakh:** Vision → `/vision/live`; baaki “coming soon”. Active = `pathname.startsWith`.

---

### Step B30 — `frontend/src/components/theme-toggle.tsx`

**Role:** Light/dark toggle without hydration flash.

**Yaad rakh:** `useSyncExternalStore` mount gate — pehle placeholder, phir real button (flash avoid).

---

### Step B31 — `frontend/src/app/(dashboard)/vision/live/page.tsx`

**Role:** Page shell (**server**) + `<LiveDetection />` client child.

**Yaad rakh:** thin server page = fast HTML + SEO heading; interactive JS sirf client island mein.

---

## Phase B3 — Auth BFF (ticket)

### Step B32 — `frontend/src/app/api/vision/ticket/route.ts`

**Role:** Server-only BFF — vision-service se short-lived WS ticket.

**Flow:**

```
Browser ──POST──► /api/vision/ticket   (Next, serverEnv + API key)
                      │
                      ▼
              vision-service POST /api/vision/stream/ticket
                      │
Browser ◄──── { ticket, expires_at, ttl_s }
   │
   └── new WebSocket(`${WS_URL}/api/vision/stream?ticket=…`)
```

**Yaad rakh:**

- Upstream 401 → client ko often **502** (user ki galti nahi, server key)
- HMAC TypeScript mein **dobara nahi** — Python single source
- Timeout / 503 = `make vision` / service down

---

## Phase B4 — Pure libs (frame + draw)

### Step B33 — `frontend/src/features/vision/lib/capture.ts`

**Role:** Video → downscaled JPEG base64 (React-free).

**Key:** `captureFrame(video, maxDimension)` → `{ image, width, height, capturedAt }` ya `null`.

**Yaad rakh:**

- Scratch canvas **reuse** (GC/jank kam)
- Base64 **bina** `data:` prefix
- Max dimension server kehti hai (~1280) — bara frame = slow upload, accuracy nahi barhti
- `videoWidth/Height === 0` → `null` (metadata pehle)

---

### Step B34 — `frontend/src/features/vision/lib/draw.ts`

**Role:** Canvas overlay boxes + age styling + HiDPI.

**Key:** `drawDetections`, `styleForAge`, `clearCanvas`.

**Age honesty:**

| Age | Look |
|-----|------|
| &lt; 1.5s | Solid green — fresh |
| 1.5–4s | Fade + dashed — aging |
| &gt; 4s | Amber — stale |

**Yaad rakh:** boxes source frame pixel space → screen scale; `devicePixelRatio` warna retina blurry; `styleForAge` HUD bhi share karta hai.

---

## Phase B5 — Hooks (business logic)

### Step B35 — `frontend/src/features/vision/hooks/use-camera.ts`

**Role:** Webcam lifecycle — `getUserMedia`, status, cleanup.

**Status:** `idle | requesting | live | denied | error`

**Teen classic bugs handle:**

1. **Track leak** — har exit pe `track.stop()` (warna LED on)
2. **Race** — `requestId` se stale stream discard
3. **Dimensions timing** — `loadedmetadata` wait

**Yaad rakh:** `muted` + `playsInline` video par zaroori (iOS/autoplay).

---

### Step B36 — `frontend/src/features/vision/hooks/use-detection-socket.ts`

**Role:** Ticket → WS → configure → pull frames → detections + reconnect.

**Key exports:** `useDetectionSocket`, `ConnectionStatus`, `DetectionResult`, `SessionStats`.

**Internal flow:**

```
connect()
  → POST /api/vision/ticket
  → WebSocket(?ticket=)
  → onopen: configure(labels)
  → on message:
       session_ready → stats
       request_frame → captureFrame → send frame
       detections → setResult (boxes)
       error → toast / status
  → unexpected close → exponential backoff (max 5)
       4401 / 4429 → NO retry
```

**Yaad rakh:**

- `pendingFrames` map mein sirf w/h/`capturedAt` — poori JPEG memory mein nahi
- Bookkeeping **refs**; UI fields **state**
- Mid-session labels → `updateLabels` / naya `configure` — reconnect nahi

---

## Phase B6 — Feature UI

### Step B37 — `frontend/src/features/vision/components/live-detection.tsx`

**Role:** **Orchestra** — camera + socket + controls jorta hai.

**Yaad rakh:** business logic hooks mein; yahan intent → actions. Guards: camera `live` + ≥1 label pehle detect. Grid: video left, controls/stats right.

---

### Step B38 — `frontend/src/features/vision/components/camera-feed.tsx`

**Role:** `<video>` + overlay `<canvas>` + idle/error overlays.

**Yaad rakh:** RENDER loop `requestAnimationFrame` ~60fps; result **ref** mein — har detection par loop restart nahi. Canvas `pointer-events-none`. Age = `Date.now() - capturedAt`.

---

### Step B39 — `frontend/src/features/vision/components/label-prompt.tsx`

**Role:** Open-vocabulary label chips + suggestions (max 10).

**Yaad rakh:** free text (“my phone”), fixed COCO list nahi. Case-insensitive dedupe. Zyada labels = slower.

---

### Step B40 — `frontend/src/features/vision/components/connection-badge.tsx`

**Role:** Socket status pill (Detecting / Reconnecting / Error…).

**Yaad rakh:** thin presentational — har `ConnectionStatus` ka color/dot.

---

### Step B41 — `frontend/src/features/vision/components/session-stats.tsx`

**Role:** HUD — frames sent/received, latency, provider, box age.

**Yaad rakh:** slow model = “soch raha hai” feel. Colors `styleForAge` se canvas se match. ~100ms tick age ke liye.

---

### Step B42 — `frontend/src/features/vision/CONCEPTS.md`

**Role:** Frontend-focused teaching doc (architecture, concepts, glossary).

**Yaad rakh:** deep “kyun” yahan; yeh walkthrough “kaun si file / git order” yahan. Dono saath padho.

---

## Phase B7 — shadcn UI primitives

Path: `frontend/src/components/ui/`

| File | Live detection mein role |
|------|---------------------------|
| `button.tsx` | Start/Stop camera & detecting |
| `card.tsx` | Side panel shell |
| `badge.tsx` | Label chips + connection look |
| `input.tsx` | Label text field |
| `label.tsx` | Accessible form labels |
| `switch.tsx` | “Show confidence” toggle |
| `separator.tsx` | Stats section dividers |
| `sonner.tsx` | Toast host (Providers) |
| `tooltip.tsx` | Tooltip primitives |
| `alert.tsx` | Installed; live page abhi direct use nahi |
| `skeleton.tsx` | Loading placeholder (future) |
| `slider.tsx` | Future threshold UI |
| `select.tsx` | Future camera device picker (`useCamera` already has `devices`) |

**Yaad rakh:** Base-nova shadcn on `@base-ui/react`. Feature logic UI kit mein mat daalo — composition LiveDetection / LabelPrompt mein.

---

# PART C — End-to-end (dono sides mil ke)

## Ek detection round (file pointers ke saath)

```
1. User / → page.tsx redirect → vision/live/page.tsx
2. LiveDetection mount
3. Start camera → use-camera.ts → getUserMedia → CameraFeed video
4. LabelPrompt → labels state
5. Start detecting → use-detection-socket.connect
6. POST api/vision/ticket/route.ts
      → serverEnv (env.ts)
      → vision-service routers/stream.py create_stream_ticket
      → security.mint_stream_ticket
7. WebSocket(clientEnv WS + ?ticket=)
      → stream.py verify + limiter + session_ready
8. Client configure (protocol.ts ↔ schemas/stream.py)
9. Server request_frame
10. capture.ts → frame message
11. streaming/session.py handle_frame → VisionService.detect
12. detections message
13. CameraFeed rAF → draw.ts boxes (age fade)
14. SessionStatsPanel / ConnectionBadge update
15. Dobara step 9… jab tak Stop
```

## Folder map (dono)

```
vision-service/                          frontend/
├── .env.example (STREAM_*)              ├── package.json, tsconfig, next.config…
├── app/config.py                        ├── src/lib/env.ts
├── app/core/security.py                 ├── src/app/api/vision/ticket/route.ts
├── app/schemas/stream.py  ←mirror→      ├── src/features/vision/lib/protocol.ts
├── app/streaming/session.py             ├── …/lib/capture.ts, draw.ts
├── app/routers/stream.py                ├── …/hooks/use-camera.ts
├── app/main.py                          │                 use-detection-socket.ts
└── tests/test_stream.py                 └── …/components/live-detection.tsx
                                              camera-feed, label-prompt,
                                              connection-badge, session-stats
```

## Mental model — ek line

> **Camera continuous chalti hai; model kabhi-kabhi bolta hai “is frame mein yeh boxes the”; UI un purane boxes ko smooth + honest fade ke saath dikhati rehti hai jab tak naya result na aaye.**

---

## Checklist — koi file miss to nahi?

### Staged `vision-service/` (11)

- [x] `.env.example`
- [x] `README.md`
- [x] `app/config.py`
- [x] `app/core/security.py`
- [x] `app/main.py`
- [x] `app/routers/stream.py`
- [x] `app/schemas/__init__.py`
- [x] `app/schemas/stream.py`
- [x] `app/streaming/__init__.py`
- [x] `app/streaming/session.py`
- [x] `tests/test_stream.py`

### Untracked `frontend/` (git status)

- [x] Root: `.gitignore`, `AGENTS.md`, `CLAUDE.md`, `README.md`, `components.json`, `eslint.config.mjs`, `next.config.ts`, `package.json`, `pnpm-lock.yaml`, `pnpm-workspace.yaml`, `postcss.config.mjs`, `tsconfig.json`
- [x] `public/` — 5 SVGs
- [x] `src/app/` — layout, page, globals, favicon, dashboard layout, vision/live page, ticket route
- [x] `src/components/` — app-nav, providers, theme-toggle + 13 ui/*
- [x] `src/features/vision/` — CONCEPTS + 5 components + 2 hooks + 3 lib
- [x] `src/lib/` — env, utils, vision-schema.d.ts

### Local only (gitignore, lekin setup ke liye)

- [x] `frontend/.env.example`, `frontend/.env.local` (documented Step B19)

---

*Based on current git staged + untracked tree. Protocol / env / file add ho to is checklist + relevant steps update karna.*
