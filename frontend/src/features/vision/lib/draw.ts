import type { Detection } from "./protocol";

/**
 * Canvas overlay par detection boxes draw karta hai.
 *
 * DESIGN — dekhne mein sabse ahem faisla:
 * Backend ~5s per detection leta hai. Iska matlab har box "maazi ke baare mein
 * ek daawa" hai, na ke abhi ka sach. Agar hum har box ko ek jaisa solid green
 * dikhayein to UI jhoot bol rahi hoti hai.
 *
 * Isliye box ki UMAR uski shakal badalti hai:
 *   fresh (<1.5s)  → solid, bright green, poora opaque
 *   aging (1.5-4s) → halka fade, dashed border
 *   stale (>4s)    → kaafi transparent, amber — "ispe bharosa mat karo"
 *
 * Yeh honest UI hai: user ko turant nazar aata hai ke data purana ho raha hai,
 * chahe camera hil chuka ho.
 */

// Fresh green — dark video par acha contrast, aur "detected" ka standard rang.
const FRESH_RGB = [34, 197, 94] as const; // tailwind green-500
const STALE_RGB = [245, 158, 11] as const; // tailwind amber-500

const FRESH_MS = 1_500;
const STALE_MS = 4_000;

export interface DrawOptions {
  /** Woh frame size jis par detection chali — boxes isi space mein hain. */
  sourceWidth: number;
  sourceHeight: number;
  /** Box kitna purana hai (ms). Staleness styling isi se aati hai. */
  ageMs: number;
  /** Confidence label dikhani hai? (LocateAnything scores nahi deti.) */
  showConfidence?: boolean;
}

/**
 * Age → visual treatment. Alag function isliye hai ke ise HUD bhi use karti
 * hai (legend ka rang) — logic ek jagah rehta hai.
 */
export function styleForAge(ageMs: number) {
  if (ageMs <= FRESH_MS) {
    return { rgb: FRESH_RGB, alpha: 1, dash: [] as number[], state: "fresh" as const };
  }
  if (ageMs <= STALE_MS) {
    // FRESH_MS→STALE_MS ke darmiyan 1 se 0.65 tak linear fade.
    const progress = (ageMs - FRESH_MS) / (STALE_MS - FRESH_MS);
    return {
      rgb: FRESH_RGB,
      alpha: 1 - progress * 0.35,
      dash: [8, 4],
      state: "aging" as const,
    };
  }
  return { rgb: STALE_RGB, alpha: 0.5, dash: [4, 4], state: "stale" as const };
}

const rgba = (rgb: readonly [number, number, number] | typeof FRESH_RGB, a: number) =>
  `rgba(${rgb[0]}, ${rgb[1]}, ${rgb[2]}, ${a})`;

/**
 * Saare boxes draw karta hai. Canvas ko khud clear karta hai, isliye caller
 * ko sirf har frame par yeh call karni hoti hai.
 */
export function drawDetections(
  canvas: HTMLCanvasElement,
  detections: Detection[],
  options: DrawOptions,
): void {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  // ── HiDPI handling ──────────────────────────────────────────────────
  // Canvas ka CSS size aur uska backing-store size alag cheezein hain.
  // Retina par devicePixelRatio ke bagair sab kuch blurry lagta hai.
  const dpr = window.devicePixelRatio || 1;
  const cssWidth = canvas.clientWidth;
  const cssHeight = canvas.clientHeight;

  if (
    canvas.width !== Math.round(cssWidth * dpr) ||
    canvas.height !== Math.round(cssHeight * dpr)
  ) {
    canvas.width = Math.round(cssWidth * dpr);
    canvas.height = Math.round(cssHeight * dpr);
  }

  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, cssWidth, cssHeight);

  if (detections.length === 0) return;

  // ── Coordinate mapping ──────────────────────────────────────────────
  // Boxes SENT frame ke pixel space mein hain (e.g. 1280x720), lekin canvas
  // display size par hai (e.g. 800x450). Dono ke beech scale karna zaroori
  // hai warna boxes galat jagah lagenge.
  const scaleX = cssWidth / options.sourceWidth;
  const scaleY = cssHeight / options.sourceHeight;

  const { rgb, alpha, dash } = styleForAge(options.ageMs);
  const stroke = rgba(rgb, alpha);

  for (const detection of detections) {
    const [x1, y1, x2, y2] = detection.box;
    const x = x1 * scaleX;
    const y = y1 * scaleY;
    const width = (x2 - x1) * scaleX;
    const height = (y2 - y1) * scaleY;

    // ── Box ──
    ctx.save();
    ctx.setLineDash(dash);
    ctx.strokeStyle = stroke;
    ctx.lineWidth = 3;
    // Halka glow — dark ya busy video par box ko alag dikhata hai.
    ctx.shadowColor = rgba(rgb, alpha * 0.5);
    ctx.shadowBlur = 8;
    ctx.strokeRect(x, y, width, height);
    ctx.restore();

    // ── Corner accents ──
    // Chaar konon par mote strokes — yeh "targeting reticle" ka ehsaas dete
    // hain aur box ko halki dashed state mein bhi readable rakhte hain.
    const corner = Math.min(20, width * 0.25, height * 0.25);
    if (corner > 4) {
      ctx.save();
      ctx.strokeStyle = rgba(rgb, alpha);
      ctx.lineWidth = 4;
      ctx.lineCap = "round";
      ctx.beginPath();
      // top-left
      ctx.moveTo(x, y + corner);
      ctx.lineTo(x, y);
      ctx.lineTo(x + corner, y);
      // top-right
      ctx.moveTo(x + width - corner, y);
      ctx.lineTo(x + width, y);
      ctx.lineTo(x + width, y + corner);
      // bottom-right
      ctx.moveTo(x + width, y + height - corner);
      ctx.lineTo(x + width, y + height);
      ctx.lineTo(x + width - corner, y + height);
      // bottom-left
      ctx.moveTo(x + corner, y + height);
      ctx.lineTo(x, y + height);
      ctx.lineTo(x, y + height - corner);
      ctx.stroke();
      ctx.restore();
    }

    // ── Label chip ──
    const text = options.showConfidence
      ? `${detection.label} ${Math.round(detection.confidence * 100)}%`
      : detection.label;

    ctx.save();
    ctx.font =
      "600 13px ui-sans-serif, system-ui, -apple-system, 'Segoe UI', sans-serif";
    const paddingX = 8;
    const chipHeight = 22;
    const chipWidth = ctx.measureText(text).width + paddingX * 2;

    // Agar box screen ke top se laga ho to label bahar chala jayega —
    // us soorat mein usay box ke ANDAR rakho.
    const labelY = y - chipHeight - 2 < 0 ? y + 2 : y - chipHeight - 2;

    ctx.fillStyle = rgba(rgb, alpha);
    ctx.beginPath();
    ctx.roundRect(x, labelY, chipWidth, chipHeight, 4);
    ctx.fill();

    // Gehre green par safed text — contrast ratio aaram se readable hai.
    ctx.fillStyle = `rgba(255, 255, 255, ${Math.min(1, alpha + 0.2)})`;
    ctx.textBaseline = "middle";
    ctx.fillText(text, x + paddingX, labelY + chipHeight / 2);
    ctx.restore();
  }
}

/** Canvas clear karta hai (jab detection band ho ya labels badlein). */
export function clearCanvas(canvas: HTMLCanvasElement): void {
  const ctx = canvas.getContext("2d");
  ctx?.clearRect(0, 0, canvas.width, canvas.height);
}
