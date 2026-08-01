"use client";

import { CameraOff, Loader2, VideoOff } from "lucide-react";
import { useEffect, useRef } from "react";

import { cn } from "@/lib/utils";

import type { CameraStatus } from "../hooks/use-camera";
import type { DetectionResult } from "../hooks/use-detection-socket";
import { clearCanvas, drawDetections } from "../lib/draw";

interface CameraFeedProps {
  videoRef: React.RefObject<HTMLVideoElement | null>;
  status: CameraStatus;
  error: string | null;
  result: DetectionResult | null;
  showConfidence?: boolean;
}

/**
 * Video + detection overlay.
 *
 * ── Do loops, do raftaarein ─────────────────────────────────────────────
 * Yeh poore feature ka markazi idea hai:
 *
 *   RENDER loop (yeh component, ~60fps) — video chalti rehti hai aur AAKHRI
 *     known boxes har frame par dobara draw hote hain, unki umar ke hisaab se
 *     fade hote hue. Yeh kabhi model ka intezaar nahi karta.
 *
 *   DETECT loop (backend, ~0.2fps) — boxes ko sach se dobara anchor karta hai.
 *
 * Isi wajah se UI smooth mehsoos hoti hai jabke model 5 second leta hai. Agar
 * hum sirf detection aane par draw karte to boxes 5 second tak jame rehte aur
 * phir achanak jump karte — yeh bura lagta hai aur jhoot bhi bolta hai.
 *
 * requestAnimationFrame isliye (setInterval nahi) ke browser tab background
 * mein jate hi isay rok deta hai — battery aur CPU dono bachte hain.
 */
export function CameraFeed({
  videoRef,
  status,
  error,
  result,
  showConfidence = false,
}: CameraFeedProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  // Latest result ko ref mein mirror karte hain taake animation loop ko
  // result badalne par restart na karna pare (warna har detection par ek
  // naya rAF chain shuru hota).
  const resultRef = useRef<DetectionResult | null>(result);
  const showConfidenceRef = useRef(showConfidence);

  useEffect(() => {
    resultRef.current = result;
  }, [result]);

  useEffect(() => {
    showConfidenceRef.current = showConfidence;
  }, [showConfidence]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    let frameHandle = 0;

    const render = () => {
      frameHandle = requestAnimationFrame(render);

      const current = resultRef.current;
      if (!current) {
        clearCanvas(canvas);
        return;
      }

      // Age CLIENT ke clock se — capture aur ab, dono client-side. Isliye
      // server-client clock skew is calculation ko kharab nahi karta.
      drawDetections(canvas, current.detections, {
        sourceWidth: current.sourceWidth,
        sourceHeight: current.sourceHeight,
        ageMs: Date.now() - current.capturedAt,
        showConfidence: showConfidenceRef.current,
      });
    };

    frameHandle = requestAnimationFrame(render);
    return () => cancelAnimationFrame(frameHandle);
  }, []);

  return (
    <div className="relative aspect-video w-full overflow-hidden rounded-xl border bg-black">
      {/*
        muted + playsInline — dono zaroori hain warna iOS Safari inline play
        nahi karta aur autoplay policy block kar deti hai.
      */}
      <video
        ref={videoRef}
        muted
        playsInline
        className={cn(
          "size-full object-contain transition-opacity duration-300",
          status === "live" ? "opacity-100" : "opacity-0",
        )}
      />

      {/*
        Overlay canvas — video ke bilkul upar, pointer-events-none taake
        neeche ke controls click ho sakein. Boxes yahan bante hain, server
        ki image par kabhi nahi.
      */}
      <canvas
        ref={canvasRef}
        className="pointer-events-none absolute inset-0 size-full"
      />

      {status !== "live" && (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 p-6 text-center">
          {status === "requesting" ? (
            <>
              <Loader2 className="size-8 animate-spin text-muted-foreground" />
              <p className="text-sm text-muted-foreground">
                Waiting for camera permission…
              </p>
            </>
          ) : status === "denied" ? (
            <>
              <CameraOff className="size-8 text-destructive" />
              <p className="max-w-sm text-sm text-muted-foreground">{error}</p>
            </>
          ) : status === "error" ? (
            <>
              <VideoOff className="size-8 text-destructive" />
              <p className="max-w-sm text-sm text-muted-foreground">{error}</p>
            </>
          ) : (
            <>
              <VideoOff className="size-8 text-muted-foreground" />
              <p className="text-sm text-muted-foreground">
                Camera is off. Start it to begin detecting.
              </p>
            </>
          )}
        </div>
      )}
    </div>
  );
}
