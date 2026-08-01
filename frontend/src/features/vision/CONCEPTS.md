# Live Object Detection — Kya Banaya Hai, Kaise Kaam Karta Hai

Yeh document aapke **frontend live detection** feature ko samjhata hai: kya build ho raha hai, har file ka role, aur important concepts (camera, WebSocket, labels, boxes).

---

## 1. Seedha jawab: hum kya kar rahe hain?

Aap ek **live camera detection UI** bana rahe ho:

1. Browser se **webcam** on hoti hai.
2. User **labels** likhta hai — jaise `"my phone"`, `"coffee cup"` (open vocabulary — fixed COCO classes nahi).
3. Frontend **WebSocket** se vision backend (port `8001`) se judta hai.
4. Backend kehte hi: *"frame bhejo"* — frontend **current camera frame** JPEG bana ke bhejta hai.
5. Backend model chala ke **boxes + labels** wapas bhejta hai.
6. Frontend un boxes ko video ke **upar canvas** par draw karta hai.

**Important:** Detection slow hai (~kai seconds). Isliye UI deliberately **honest** hai — purane boxes fade / amber ho jate hain taake user samjhe: yeh abhi ka exact position nahi, last known claim hai.

---

## 2. User flow (button se button)

```
Start camera  →  labels add karo  →  Start detecting
      ↓                ↓                    ↓
  webcam LED on    "my phone" etc.    ticket → WebSocket → frames
      ↓                                     ↓
  video dikhe                        boxes canvas par
      ↓                                     ↓
Stop camera / Stop detecting        connection band
```

| Step | Kya hota hai |
|------|----------------|
| Start camera | Browser permission + `getUserMedia` stream |
| Add labels | Open-vocabulary prompts (max 10) |
| Start detecting | Ticket lo → WS connect → `configure` → frames |
| Live | Server `request_frame` → client frame → `detections` |
| Labels change mid-session | Naya `configure` — reconnect ki zaroorat nahi |
| Stop detecting | WS close, boxes clear |
| Stop camera | Tracks stop (LED off) |

---

## 3. Folder map — kaun si file kya karti hai

```
src/app/(dashboard)/vision/live/page.tsx     → page shell (server)
src/app/api/vision/ticket/route.ts          → secret se ticket mint (server)

src/features/vision/
├── components/
│   ├── live-detection.tsx   → sab ko jorta hai (orchestra)
│   ├── camera-feed.tsx      → video + overlay canvas (~60fps draw)
│   ├── label-prompt.tsx     → "kya dhundo?" input
│   ├── connection-badge.tsx → Detecting / Error / …
│   └── session-stats.tsx    → latency, box age HUD
├── hooks/
│   ├── use-camera.ts        → webcam lifecycle
│   └── use-detection-socket.ts → WebSocket + protocol
└── lib/
    ├── protocol.ts          → message shapes (zod)
    ├── capture.ts           → video → JPEG base64
    └── draw.ts              → boxes draw + age styling
```

**Rule of thumb:**

- **Page** = static heading (server)
- **LiveDetection** = buttons + state wiring (client)
- **Hooks** = business logic (camera / socket)
- **lib** = pure helpers (capture, draw, parse) — React se azad

---

## 4. Architecture — do loops (sabse important idea)

Yeh feature ka **core design** hai:

### A) RENDER loop (~60 fps) — `CameraFeed`

- Browser `requestAnimationFrame` se har frame canvas clear + boxes dobara draw karta hai.
- Model ka **intezaar nahi** karta.
- Last known boxes dikhate rehte hain, unki **age** ke hisaab se fade.

### B) DETECT loop (~0.2 fps / slow) — backend + socket

- Server jab free ho, `request_frame` bhejta hai.
- Client **usi waqt** ka frame capture karke bhejta hai.
- Response aate hi boxes update.

**Kyun alag?** Agar sirf detection aane par draw karte, boxes 5s jamate phir jump karte — bura lagta + jhoot. Ab video smooth, boxes honest.

```
Camera video ──────────────────────────────► screen (continuous)
                     │
                     │  (sirf jab server maange)
                     ▼
              JPEG frame ──WS──► Vision model
                     ▲                │
                     │                ▼
              request_frame      detections (boxes)
                     │                │
                     └──── WS ◄───────┘
                                      │
                                      ▼
                              Canvas overlay (redraw ~60fps)
```

---

## 5. Concept: Open-vocabulary detection

Traditional YOLO: sirf fixed classes (`person`, `car`, …).

Yahan: user **kisi bhi text** se describe karta hai — `"red water bottle"`, `"my glasses"`.

- UI: `LabelPrompt` — chips + suggestions
- Cap: **10 labels** (zyada = slower inference)
- Session ke dauran labels badlein → `configure` dubara; purane boxes turant clear

---

## 6. Concept: Camera (`useCamera`)

Browser API: `navigator.mediaDevices.getUserMedia`.

| Status | Matlab |
|--------|--------|
| `idle` | Band |
| `requesting` | Permission / stream mang raha |
| `live` | Video chal rahi |
| `denied` | User ne block kiya |
| `error` | Camera busy / nahi mili / HTTPS issue |

**Teen classic bugs jo yahan handle hain:**

1. **Track leak** — tracks `stop()` na ho to LED on rehti hai. Har exit path par stop.
2. **Race on restart** — tezi se start/stop → stale stream jeet na jaye (`requestId`).
3. **Dimensions timing** — width/height pehle `0`; `loadedmetadata` ka wait.

`muted` + `playsInline` video par zaroori (iOS / autoplay).

---

## 7. Concept: Auth ticket (kyun alag API route?)

WebSocket browser se **custom headers** (`X-API-Key`) nahi bhej sakta. Aur API key ko frontend mein daalna **leak** hai.

**Flow:**

```
Browser ──POST──► Next.js /api/vision/ticket
                      │
                      │  (server: VISION_API_KEY)
                      ▼
                 Vision service /stream/ticket
                      │
                      ▼
                 short-lived ticket (≈60s)
                      │
Browser ◄─────────────┘
   │
   └── ws://…/stream?ticket=…
```

Secrets: `VISION_API_KEY`, `VISION_SERVICE_URL` → **server only**  
Public: `NEXT_PUBLIC_VISION_WS_URL` → browser (sirf WS URL)

---

## 8. Concept: Pull-based WebSocket protocol

**Push (galat approach):** client har 200ms frame bheje → queue → 40s purane boxes.

**Pull (yahan):** server free ho tab `request_frame` → client **abhi** ka frame.

### Server → Client

| type | Matlab |
|------|--------|
| `session_ready` | Session id, provider, max frame size |
| `request_frame` | "Main free — taza frame bhejo" |
| `detections` | Boxes + latency + `frame_id` |
| `error` | Error message |

### Client → Server

| type | Matlab |
|------|--------|
| `configure` | Labels (aur optional threshold) |
| `frame` | `frame_id` + base64 JPEG + `captured_at` |
| `stop` | Session band |

Messages `protocol.ts` mein **zod** se validate — malformed WS message UI crash nahi karti.

**Reconnect:** unexpected close → exponential backoff (1s, 2s, 4s… max 10s), max 5 tries. Auth fail (`4401`) / capacity (`4429`) par retry nahi.

---

## 9. Concept: Frame capture (`capture.ts`)

Video → offscreen canvas → **JPEG** (quality ~0.7) → base64 (bina `data:` prefix).

- **Downscale** max dimension tak (server kehti hai, default ~1280) — bara frame = slow upload, accuracy nahi barhti.
- Scratch canvas **reuse** — har frame naya canvas = GC / jank.
- `pendingFrames` map mein sirf **width/height/capturedAt** — poori image memory mein nahi.

Boxes hamesha **us frame ke pixel space** mein aate hain jo bheja gaya tha — isliye size yaad rakhna zaroori.

---

## 10. Concept: Drawing + staleness (`draw.ts`)

Boxes canvas par, video ke bilkul upar (`pointer-events-none`).

**Coordinate mapping:** model boxes e.g. 1280×720 space mein; screen canvas chhota ho sakta hai → `scaleX` / `scaleY`.

**Age styling (honest UI):**

| Age | Look | Matlab |
|-----|------|--------|
| &lt; 1.5s | Solid green | Fresh |
| 1.5–4s | Fade + dashed | Aging |
| &gt; 4s | Amber, transparent | Stale — bharosa kam |

`ageMs = Date.now() - capturedAt` — **client clock** dono taraf, server-client skew se kharab nahi.

HiDPI: `devicePixelRatio` se canvas backing store — warna retina par blurry boxes.

---

## 11. Concept: Session stats HUD

Numbers "flex" nahi — slow model ke saath user ko dikhana chahiye:

- Frames sent / results received
- Last + average latency
- Provider name
- **Box age** (same fresh/aging/stale colors)

Taake feeling "UI tooti" ki jagah "model soch raha hai".

---

## 12. Next.js pieces (thodi context)

| Idea | Yahan kaise |
|------|-------------|
| Route group `(dashboard)` | URL mein nahi aata → `/vision/live` |
| Server vs Client | Page server; `LiveDetection` `"use client"` |
| Root `/` | Redirect → `/vision/live` |
| Env split | `serverEnv()` secrets; `clientEnv` public WS URL |

---

## 13. End-to-end sequence (ek detection round)

```
1. User: Start camera → getUserMedia → video live
2. User: labels = ["my phone"]
3. User: Start detecting
4. POST /api/vision/ticket → ticket
5. new WebSocket(...?ticket=...)
6. onopen → { type: "configure", labels: ["my phone"] }
7. Server → session_ready
8. Server → request_frame
9. Client captureFrame(video) → { type: "frame", frame_id: 1, image: "..." }
10. Server model run (~seconds)
11. Server → { type: "detections", frame_id: 1, detections: [{ label, box, confidence }] }
12. Client setResult → CameraFeed har rAF par drawDetections
13. Dobara step 8… jab tak Stop detecting
```

---

## 14. Mental model — ek line mein

> **Camera continuous chalti hai; model kabhi-kabhi bolta hai “is frame mein yeh boxes the”; UI un purane boxes ko smooth + honest fade ke saath dikhati rehti hai jab tak naya result na aaye.**

---

## 15. Related backend (yaad rakhne ke liye)

Frontend messages mirror karte hain:

- `vision-service` schemas / stream router  
- Ticket signing: Python `security` — Next sirf proxy karta hai, HMAC dobara implement nahi

Local typically:

- Frontend: `localhost:3000`
- Vision WS: `ws://localhost:8001`
- Ticket upstream: `http://localhost:8001`

---

## Quick glossary

| Term | Simple meaning |
|------|----------------|
| Open-vocabulary | Koi bhi text label, fixed class list nahi |
| Bounding box | `[x1, y1, x2, y2]` rectangle around object |
| WebSocket | Do-tarfa live connection (HTTP request/response nahi) |
| Pull-based | Server maange tab frame; client flood nahi |
| Ticket | Short-lived auth token for WS |
| Overlay canvas | Transparent drawing layer on top of video |
| Staleness | Kitna purana hai last detection |
| Latency | Frame bhejne se result aane tak time |

---

*Yeh document frontend `src/features/vision` ke current code par based hai. Protocol / env change ho to sections 7–8 update karna.*
