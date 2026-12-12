import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono } from "next/font/google";

import { Providers } from "@/components/providers";

import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: {
    default: "AetherOS",
    // Har page apna title deta hai; yeh usay suffix laga deta hai.
    template: "%s · AetherOS",
  },
  description:
    "AetherOS — agentic business operating system: goals, agents, workflows and human-in-the-loop governance.",
};

/**
 * Viewport config — Next 14+ mein yeh `metadata` se ALAG export hai
 * (`metadata.colorScheme` deprecated hai).
 *
 * `colorScheme: "light dark"` `<meta name="color-scheme">` emit karta hai, jo
 * browser aur dark-mode extensions ko batata hai ke page apni theming khud
 * sambhalta hai — inko SVG/colors overwrite karne ki zaroorat nahi.
 */
export const viewport: Viewport = {
  colorScheme: "light dark",
};

/**
 * Root layout — SERVER component (koi "use client" nahi).
 *
 * Yeh ahem hai: saara client-side machinery `<Providers>` mein qaid hai, jo
 * khud ek client component hai. Isliye har page by default server-rendered
 * rehta hai aur sirf woh hisse client par jate hain jinhein waqai chahiye.
 * RAG aur agents ke pages baad mein isi shell mein aa jayenge.
 */
export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    // suppressHydrationWarning — next-themes server ke pehle render ke baad
    // <html> par class add karta hai; yeh us ek expected mismatch ko silence
    // karta hai (sirf is element par, poori app par nahi).
    <html
      lang="en"
      suppressHydrationWarning
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col bg-background text-foreground">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
