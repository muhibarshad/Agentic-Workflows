"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type CameraStatus = "idle" | "requesting" | "live" | "denied" | "error";

interface UseCameraResult {
  videoRef: React.RefObject<HTMLVideoElement | null>;
  status: CameraStatus;
  error: string | null;
  /** Actual negotiated resolution — requested se alag ho sakti hai. */
  dimensions: { width: number; height: number } | null;
  devices: MediaDeviceInfo[];
  deviceId: string | null;
  start: (deviceId?: string) => Promise<void>;
  stop: () => void;
}

/**
 * Webcam lifecycle management.
 *
 * getUserMedia ke teen aise pehlu hain jo aksar bugs banate hain, aur yeh hook
 * teenon ko handle karta hai:
 *
 *  1. TRACK LEAK — agar stream ke tracks explicitly stop na karo to camera ka
 *     LED on hi rehta hai. Har exit path (unmount, restart, manual stop) par
 *     `stopTracks()` guaranteed chalta hai.
 *
 *  2. RACE ON RESTART — user tezi se camera switch kare to do concurrent
 *     getUserMedia calls chal sakti hain aur purani jeet sakti hai. Ek
 *     monotonic `requestIdRef` se stale result discard karte hain.
 *
 *  3. DIMENSIONS TIMING — video ki asli width/height `loadedmetadata` se PEHLE
 *     0 hoti hai. Overlay canvas ko sahi size chahiye, isliye hum us event ka
 *     intezaar karte hain.
 */
export function useCamera(): UseCameraResult {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const requestIdRef = useRef(0);

  const [status, setStatus] = useState<CameraStatus>("idle");
  const [error, setError] = useState<string | null>(null);
  const [dimensions, setDimensions] = useState<{
    width: number;
    height: number;
  } | null>(null);
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [deviceId, setDeviceId] = useState<string | null>(null);

  const stopTracks = useCallback(() => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
  }, []);

  const start = useCallback(
    async (requestedDeviceId?: string) => {
      // Har naye attempt ko ek id do; purane attempts ka result ignore karenge.
      const requestId = ++requestIdRef.current;

      if (!navigator.mediaDevices?.getUserMedia) {
        setStatus("error");
        setError(
          "Camera API unavailable. This requires HTTPS or localhost.",
        );
        return;
      }

      setStatus("requesting");
      setError(null);
      stopTracks(); // pehle wali stream band — warna do cameras on reh jate

      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: requestedDeviceId
            ? { deviceId: { exact: requestedDeviceId } }
            : // "ideal" (exact nahi) — agar camera 1280x720 support na kare to
              // browser closest match de deta hai, fail nahi karta.
              { width: { ideal: 1280 }, height: { ideal: 720 } },
          audio: false,
        });

        // Stale attempt? Turant cleanup karo warna camera on reh jayega.
        if (requestId !== requestIdRef.current) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }

        streamRef.current = stream;
        const video = videoRef.current;
        if (video) {
          video.srcObject = stream;
          await video.play().catch(() => {
            // Autoplay policy — video muted+playsInline hai isliye aam taur
            // par nahi hota, lekin hota hai to crash nahi karna chahiye.
          });
        }

        const track = stream.getVideoTracks()[0];
        setDeviceId(track?.getSettings().deviceId ?? null);
        setStatus("live");

        // Device labels sirf permission milne ke BAAD populate hoti hain,
        // isliye enumerate yahan karte hain, start se pehle nahi.
        void navigator.mediaDevices
          .enumerateDevices()
          .then((all) =>
            setDevices(all.filter((d) => d.kind === "videoinput")),
          )
          .catch(() => undefined);
      } catch (err) {
        if (requestId !== requestIdRef.current) return;

        const name = err instanceof DOMException ? err.name : "";
        if (name === "NotAllowedError" || name === "SecurityError") {
          setStatus("denied");
          setError(
            "Camera access was blocked. Allow it in your browser's address bar, then try again.",
          );
        } else if (name === "NotFoundError" || name === "OverconstrainedError") {
          setStatus("error");
          setError("No camera found matching the requested settings.");
        } else if (name === "NotReadableError") {
          setStatus("error");
          setError("The camera is already in use by another application.");
        } else {
          setStatus("error");
          setError(err instanceof Error ? err.message : "Could not start camera.");
        }
      }
    },
    [stopTracks],
  );

  const stop = useCallback(() => {
    requestIdRef.current++; // in-flight attempts invalidate karo
    stopTracks();
    if (videoRef.current) videoRef.current.srcObject = null;
    setStatus("idle");
    setDimensions(null);
  }, [stopTracks]);

  // Video ki asli resolution metadata load hone par hi pata chalti hai.
  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;

    const onMetadata = () =>
      setDimensions({
        width: video.videoWidth,
        height: video.videoHeight,
      });

    video.addEventListener("loadedmetadata", onMetadata);
    return () => video.removeEventListener("loadedmetadata", onMetadata);
  }, []);

  // Unmount par camera hamesha band — sabse aam "LED on reh gaya" bug.
  useEffect(() => stopTracks, [stopTracks]);

  return {
    videoRef,
    status,
    error,
    dimensions,
    devices,
    deviceId,
    start,
    stop,
  };
}
