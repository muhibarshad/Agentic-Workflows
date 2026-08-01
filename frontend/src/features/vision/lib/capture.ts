/**
 * Video frame → base64 JPEG, backend ko bhejne ke liye.
 *
 * Yeh module deliberately React se azad hai (koi hooks nahi) — pure functions
 * test karne aasan hain aur inhe kahin se bhi call kiya ja sakta hai.
 */

export interface CapturedFrame {
  /** Base64 JPEG payload — bina `data:` prefix ke (backend dono accept karta hai). */
  image: string;
  /** Woh dimensions jis par detection chali — box coordinates isi space mein aate hain. */
  width: number;
  height: number;
  capturedAt: number;
}

/**
 * Offscreen canvas ka singleton.
 *
 * Har frame par naya canvas banana (30fps par) GC pressure paida karta hai
 * aur mobile par jank. Ek hi canvas reuse karte hain — sirf zaroorat par resize.
 */
let scratchCanvas: HTMLCanvasElement | null = null;

function getScratchCanvas(width: number, height: number): HTMLCanvasElement {
  scratchCanvas ??= document.createElement("canvas");

  // Resize sirf tab jab zaroorat ho — canvas ki width/height set karna usay
  // clear bhi karta hai aur mehanga hai.
  if (scratchCanvas.width !== width || scratchCanvas.height !== height) {
    scratchCanvas.width = width;
    scratchCanvas.height = height;
  }
  return scratchCanvas;
}

/**
 * Current video frame capture karta hai, `maxDimension` tak downscale karke.
 *
 * DOWNSCALE KYUN: backend ka live cap 1280px hai, aur bara frame bhejne se
 * sirf upload + inference slow hoti hai — accuracy nahi barhti. Aspect ratio
 * preserve karte hain taake boxes distort na hon.
 *
 * Returns `null` agar video abhi ready nahi (metadata se pehle dimensions 0).
 */
export function captureFrame(
  video: HTMLVideoElement,
  options: { maxDimension: number; quality?: number },
): CapturedFrame | null {
  const { videoWidth, videoHeight } = video;
  if (!videoWidth || !videoHeight) return null;

  const scale = Math.min(
    1,
    options.maxDimension / Math.max(videoWidth, videoHeight),
  );
  const width = Math.round(videoWidth * scale);
  const height = Math.round(videoHeight * scale);

  const canvas = getScratchCanvas(width, height);
  const ctx = canvas.getContext("2d", { alpha: false });
  if (!ctx) return null;

  ctx.drawImage(video, 0, 0, width, height);

  // JPEG (PNG nahi) — photographic content par yeh 5-10x chhoti hoti hai,
  // aur upload time hi WS round-trip ka bara hissa hai.
  const dataUrl = canvas.toDataURL("image/jpeg", options.quality ?? 0.7);

  return {
    image: dataUrl.slice(dataUrl.indexOf(",") + 1),
    width,
    height,
    capturedAt: Date.now(),
  };
}
