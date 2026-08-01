import type { Metadata } from "next";

import { LiveDetection } from "@/features/vision/components/live-detection";

export const metadata: Metadata = {
  title: "Live detection",
  description:
    "Point your camera at anything and describe what to find — boxes are drawn in real time.",
};

/**
 * Live detection page — SERVER component.
 *
 * Yeh jaan-boojh kar patla hai: sirf static shell (heading, description) server
 * par render hoti hai, aur camera/WebSocket waala interactive hissa
 * `<LiveDetection>` ke client boundary ke andar hai. Isi tarah page ka HTML
 * turant aata hai aur JS sirf usi hisse ka load hota hai jise waqai chahiye.
 */
export default function LiveDetectionPage() {
  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight">
          Live detection
        </h1>
        <p className="text-sm text-muted-foreground">
          Point your camera at something, describe what to find, and it gets
          boxed as the model locates it.
        </p>
      </header>

      <LiveDetection />
    </div>
  );
}
