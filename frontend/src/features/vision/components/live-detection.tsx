"use client";

import { Camera, CircleStop, Play, Square } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";

import { useCamera } from "../hooks/use-camera";
import { useDetectionSocket } from "../hooks/use-detection-socket";
import { CameraFeed } from "./camera-feed";
import { ConnectionBadge } from "./connection-badge";
import { LabelPrompt } from "./label-prompt";
import { SessionStatsPanel } from "./session-stats";

/**
 * Live detection ka container — camera, socket, aur UI ko jorta hai.
 *
 * Yahan koi business logic nahi: camera lifecycle `useCamera` mein, protocol
 * `useDetectionSocket` mein, drawing `lib/draw` mein. Yeh component sirf unhein
 * compose karta hai aur user intent ko unke actions mein tarjuma karta hai.
 * Isi tarah har hissa alag se test aur reuse ho sakta hai.
 */
export function LiveDetection() {
  const camera = useCamera();
  const [labels, setLabels] = useState<string[]>([]);
  const [showConfidence, setShowConfidence] = useState(false);

  // Error toast — hook se aane wale errors user ko dikhane ke liye.
  const handleError = useCallback((message: string) => {
    toast.error("Detection error", { description: message });
  }, []);

  const socket = useDetectionSocket({
    videoRef: camera.videoRef,
    onError: handleError,
  });

  const isDetecting =
    socket.status === "connected" ||
    socket.status === "connecting" ||
    socket.status === "reconnecting";

  // Labels badlein aur session chal rahi ho to server ko live update bhejo —
  // reconnect ki zaroorat nahi (protocol mid-session configure allow karta hai).
  useEffect(() => {
    if (socket.status === "connected" && labels.length > 0) {
      socket.updateLabels(labels);
    }
    // socket.updateLabels stable hai (useCallback); labels par hi react karna hai.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [labels]);

  const startDetection = () => {
    if (camera.status !== "live") {
      toast.error("Camera is off", {
        description: "Start the camera before detecting.",
      });
      return;
    }
    if (labels.length === 0) {
      toast.error("Nothing to look for", {
        description: "Add at least one thing to detect.",
      });
      return;
    }
    void socket.connect(labels);
  };

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_20rem]">
      {/* ── Video column ─────────────────────────────────────────── */}
      <div className="space-y-4">
        <CameraFeed
          videoRef={camera.videoRef}
          status={camera.status}
          error={camera.error}
          result={socket.result}
          showConfidence={showConfidence}
        />

        <div className="flex flex-wrap items-center gap-2">
          {camera.status === "live" ? (
            <Button
              variant="outline"
              onClick={() => {
                socket.disconnect();
                camera.stop();
              }}
            >
              <Square className="size-4" />
              Stop camera
            </Button>
          ) : (
            <Button onClick={() => void camera.start()}>
              <Camera className="size-4" />
              Start camera
            </Button>
          )}

          {isDetecting ? (
            <Button variant="destructive" onClick={socket.disconnect}>
              <CircleStop className="size-4" />
              Stop detecting
            </Button>
          ) : (
            <Button
              onClick={startDetection}
              disabled={camera.status !== "live" || labels.length === 0}
            >
              <Play className="size-4" />
              Start detecting
            </Button>
          )}

          <ConnectionBadge status={socket.status} />
        </div>
      </div>

      {/* ── Controls column ──────────────────────────────────────── */}
      <div className="space-y-4">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Detection</CardTitle>
            <CardDescription>
              Open-vocabulary — describe anything, not just preset classes.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <LabelPrompt labels={labels} onChange={setLabels} />

            <div className="flex items-center justify-between">
              <Label htmlFor="show-confidence" className="text-sm font-normal">
                Show confidence
              </Label>
              <Switch
                id="show-confidence"
                checked={showConfidence}
                onCheckedChange={setShowConfidence}
              />
            </div>
          </CardContent>
        </Card>

        <SessionStatsPanel
          stats={socket.stats}
          result={socket.result}
          isLive={isDetecting}
        />
      </div>
    </div>
  );
}
