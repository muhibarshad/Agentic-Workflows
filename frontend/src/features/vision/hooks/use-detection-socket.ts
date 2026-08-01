"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { clientEnv } from "@/lib/env";

import { captureFrame } from "../lib/capture";
import {
  type ClientMessage,
  type Detection,
  type DetectionsMessage,
  describeCloseCode,
  parseServerMessage,
} from "../lib/protocol";

export type ConnectionStatus =
  | "idle"
  | "connecting"
  | "connected"
  | "reconnecting"
  | "closed"
  | "error";

/** Latest detection result + woh context jo usay render karne ke liye chahiye. */
export interface DetectionResult {
  detections: Detection[];
  /** Frame dimensions jin par yeh chali — box scaling ke liye zaroori. */
  sourceWidth: number;
  sourceHeight: number;
  /** Client clock par capture ka waqt — staleness isi se nikalti hai. */
  capturedAt: number;
  latencyMs: number;
  provider: string;
}

export interface SessionStats {
  framesSent: number;
  resultsReceived: number;
  lastLatencyMs: number | null;
  avgLatencyMs: number | null;
  provider: string | null;
  sessionId: string | null;
}

interface UseDetectionSocketOptions {
  videoRef: React.RefObject<HTMLVideoElement | null>;
  onError?: (message: string) => void;
}

const MAX_RECONNECT_ATTEMPTS = 5;

/**
 * Live detection ka client — pull-based protocol ka doosra hissa.
 *
 * ── Protocol (server-paced) ─────────────────────────────────────────────
 * Server `request_frame` bhejta hai jab woh FREE ho; hum us waqt ka CURRENT
 * frame capture karke bhejte hain. Hum apni marzi se timer par frames nahi
 * bhejte — yehi woh cheez hai jo queue banne se rokti hai. Agar hum
 * setInterval use karte to 5s backend ke saath 40 second purane boxes milte.
 *
 * ── Refs vs state ───────────────────────────────────────────────────────
 * Socket, frame counter, aur reconnect bookkeeping REFS mein hain, state mein
 * nahi. Wajah: yeh har message par badalte hain aur inhe render trigger nahi
 * karna chahiye. Sirf woh cheezein state mein hain jo UI dikhati hai.
 * Isi liye `onmessage` handler kabhi re-create nahi hota aur socket par ek hi
 * stable listener rehta hai.
 */
export function useDetectionSocket({
  videoRef,
  onError,
}: UseDetectionSocketOptions) {
  const socketRef = useRef<WebSocket | null>(null);
  const frameIdRef = useRef(0);
  /**
   * Bheje gaye frames ka metadata, frame_id se keyed.
   *
   * Kyun: response ke boxes us frame ke pixel space mein hain jo BHEJA gaya
   * tha. Us waqt tak video resize ho sakti hai (window resize, camera switch),
   * isliye "current" video size use karna galat boxes dega. Har frame ka apna
   * size yaad rakhna hi sahi hai.
   *
   * NOTE: yahan sirf dimensions rakhte hain, base64 image NAHI — warna kai
   * MB ke strings memory mein pade rehte.
   */
  const pendingFramesRef = useRef(
    new Map<number, { width: number; height: number; capturedAt: number }>(),
  );
  const reconnectAttemptsRef = useRef(0);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  /** Deliberate close (user ne stop kiya) — is par reconnect nahi karna. */
  const intentionalCloseRef = useRef(false);
  /** Latest labels — ref mein taake reconnect par bina stale closure ke mil jayein. */
  const labelsRef = useRef<string[]>([]);
  const maxFrameDimensionRef = useRef(1280);
  /** Latency ka running total — avg nikalne ke liye. */
  const latencyTotalRef = useRef(0);
  const onErrorRef = useRef(onError);
  /**
   * `connect` ka self-reference reconnect ke liye.
   * Function apne aap ko apni hi definition ke andar reference nahi kar sakta
   * (temporal dead zone), isliye usay ek ref mein rakh kar wahan se call karte
   * hain — aur ref hamesha latest closure deti hai.
   */
  const connectRef = useRef<((labels: string[]) => Promise<void>) | null>(null);

  // onError ko ref mein rakhte hain taake caller ka inline arrow function
  // har render par socket ko dobara wire na kare.
  useEffect(() => {
    onErrorRef.current = onError;
  }, [onError]);

  const [status, setStatus] = useState<ConnectionStatus>("idle");
  const [result, setResult] = useState<DetectionResult | null>(null);
  const [stats, setStats] = useState<SessionStats>({
    framesSent: 0,
    resultsReceived: 0,
    lastLatencyMs: null,
    avgLatencyMs: null,
    provider: null,
    sessionId: null,
  });

  const send = useCallback((message: ClientMessage) => {
    const socket = socketRef.current;
    if (socket?.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify(message));
    }
  }, []);

  /**
   * `request_frame` ka jawab — ABHI ka frame capture karke bhejo.
   * Yahan buffer/queue bilkul nahi: hamesha taza frame.
   */
  const sendCurrentFrame = useCallback(() => {
    const video = videoRef.current;
    if (!video) return;

    const frame = captureFrame(video, {
      maxDimension: maxFrameDimensionRef.current,
      quality: 0.7,
    });
    // Video abhi ready nahi — is round ko chhoro. Server ka agla
    // request_frame detections ke saath waise hi aa jayega.
    if (!frame) return;

    const frameId = ++frameIdRef.current;
    send({
      type: "frame",
      frame_id: frameId,
      image: frame.image,
      captured_at: frame.capturedAt,
    });

    // Frame ka size yaad rakho — response par box scaling ke liye chahiye.
    // (image string yahan intentionally nahi rakhi — memory.)
    pendingFramesRef.current.set(frameId, {
      width: frame.width,
      height: frame.height,
      capturedAt: frame.capturedAt,
    });
    // Map ko unbounded na hone do (agar koi response kabhi na aaye).
    if (pendingFramesRef.current.size > 10) {
      const oldest = pendingFramesRef.current.keys().next().value;
      if (oldest !== undefined) pendingFramesRef.current.delete(oldest);
    }

    setStats((prev) => ({ ...prev, framesSent: prev.framesSent + 1 }));
  }, [send, videoRef]);

  const handleDetections = useCallback((message: DetectionsMessage) => {
    const frame = pendingFramesRef.current.get(message.frame_id);
    pendingFramesRef.current.delete(message.frame_id);

    setResult({
      detections: message.detections,
      // Frame metadata mil jaye to wohi use karo; warna server ka bataya
      // image_size fallback hai (dono barabar hone chahiye).
      sourceWidth: frame?.width ?? message.image_size.width,
      sourceHeight: frame?.height ?? message.image_size.height,
      capturedAt: frame?.capturedAt ?? message.captured_at ?? Date.now(),
      latencyMs: message.latency_ms,
      provider: message.provider,
    });

    latencyTotalRef.current += message.latency_ms;
    setStats((prev) => {
      const received = prev.resultsReceived + 1;
      return {
        ...prev,
        resultsReceived: received,
        lastLatencyMs: message.latency_ms,
        avgLatencyMs: Math.round(latencyTotalRef.current / received),
        provider: message.provider,
      };
    });
  }, []);

  const connect = useCallback(
    async (labels: string[]) => {
      labelsRef.current = labels;
      intentionalCloseRef.current = false;

      setStatus(reconnectAttemptsRef.current > 0 ? "reconnecting" : "connecting");

      // ── 1. Server-side route se ticket lo ──────────────────────────────
      // Secret browser mein nahi hai; yeh route usay server par rakhta hai.
      let ticket: string;
      try {
        const response = await fetch("/api/vision/ticket", { method: "POST" });
        if (!response.ok) {
          const body = (await response.json().catch(() => ({}))) as {
            error?: string;
          };
          throw new Error(body.error ?? "Could not obtain a session ticket.");
        }
        ticket = ((await response.json()) as { ticket: string }).ticket;
      } catch (error) {
        setStatus("error");
        onErrorRef.current?.(
          error instanceof Error ? error.message : "Could not start session.",
        );
        return;
      }

      // ── 2. Connect ─────────────────────────────────────────────────────
      const url = `${clientEnv.NEXT_PUBLIC_VISION_WS_URL}/api/vision/stream?ticket=${encodeURIComponent(ticket)}`;
      const socket = new WebSocket(url);
      socketRef.current = socket;

      socket.onopen = () => {
        reconnectAttemptsRef.current = 0;
        setStatus("connected");
        // Labels bhejte hi server pehla request_frame bhej dega.
        send({ type: "configure", labels: labelsRef.current });
      };

      socket.onmessage = (event) => {
        const message = parseServerMessage(event.data);
        if (!message) return; // malformed — ignore, connection theek hai

        switch (message.type) {
          case "session_ready":
            maxFrameDimensionRef.current = message.max_frame_dimension;
            setStats((prev) => ({
              ...prev,
              sessionId: message.session_id,
              provider: message.provider,
            }));
            break;

          case "request_frame":
            // Protocol ka dil: server free hai, taza frame bhejo.
            sendCurrentFrame();
            break;

          case "detections":
            handleDetections(message);
            break;

          case "error":
            onErrorRef.current?.(message.error);
            break;
        }
      };

      socket.onclose = (event) => {
        socketRef.current = null;
        if (intentionalCloseRef.current) {
          setStatus("closed");
          return;
        }

        // Auth/capacity failures par reconnect bemaani hai — wahi natija hoga.
        const isTerminal = event.code === 4401 || event.code === 4429;
        const canRetry =
          !isTerminal && reconnectAttemptsRef.current < MAX_RECONNECT_ATTEMPTS;

        if (!canRetry) {
          setStatus("error");
          onErrorRef.current?.(describeCloseCode(event.code));
          return;
        }

        // Exponential backoff (1s, 2s, 4s… 10s cap) — service restart ho rahi
        // ho to usay hammer nahi karte.
        const attempt = ++reconnectAttemptsRef.current;
        const delay = Math.min(1000 * 2 ** (attempt - 1), 10_000);
        setStatus("reconnecting");
        // Ref ke zariye call karte hain — `connect` khud ko directly reference
        // nahi kar sakta (TDZ), aur ref se hamesha latest version milta hai.
        reconnectTimerRef.current = setTimeout(
          () => void connectRef.current?.(labelsRef.current),
          delay,
        );
      };

      socket.onerror = () => {
        // `onclose` hamesha iske baad chalta hai aur wahi asli handling karta
        // hai — yahan sirf status set karte hain, warna do errors dikhte.
        setStatus("error");
      };
    },
    [handleDetections, send, sendCurrentFrame],
  );

  // Reconnect path ko hamesha latest `connect` mile.
  useEffect(() => {
    connectRef.current = connect;
  }, [connect]);

  const disconnect = useCallback(() => {
    intentionalCloseRef.current = true;
    if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
    reconnectAttemptsRef.current = 0;

    socketRef.current?.close(1000, "Client stopped");
    socketRef.current = null;
    pendingFramesRef.current.clear();
    setStatus("idle");
    setResult(null);
  }, []);

  /** Labels live update — reconnect ki zaroorat nahi. */
  const updateLabels = useCallback(
    (labels: string[]) => {
      labelsRef.current = labels;
      setResult(null); // purane labels ke boxes turant hata do
      send({ type: "configure", labels });
    },
    [send],
  );

  // Unmount par socket band — warna server ka session slot bhara reh jata.
  useEffect(() => {
    return () => {
      intentionalCloseRef.current = true;
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      socketRef.current?.close(1000, "Component unmounted");
    };
  }, []);

  return { status, result, stats, connect, disconnect, updateLabels };
}
