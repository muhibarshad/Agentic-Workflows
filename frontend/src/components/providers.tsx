"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ThemeProvider } from "next-themes";
import { useState } from "react";

import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";

/**
 * Saare client-side providers ek jagah.
 *
 * Root layout SERVER component rehta hai aur sirf yeh ek client boundary
 * import karta hai — isliye poori app client-side nahi hoti, sirf providers
 * ka subtree hota hai.
 */
export function Providers({ children }: { children: React.ReactNode }) {
  /**
   * QueryClient ko useState ke andar banana ZAROORI hai, module scope mein
   * nahi. Module-level client saare users ke beech share ho jata (server par
   * ek hi process kai requests handle karta hai) — yaani ek user ka cached
   * data doosre ko mil sakta tha. useState har request/mount ke liye alag
   * instance guarantee karta hai.
   */
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            // 1 minute — window focus par har baar refetch na ho.
            staleTime: 60_000,
            retry: 1,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider
        attribute="class"
        defaultTheme="system"
        enableSystem
        disableTransitionOnChange
      >
        {/* NOTE: `delay` (Base UI), not Radix's `delayDuration`. */}
        <TooltipProvider delay={300}>
          {children}
          <Toaster richColors closeButton position="top-right" />
        </TooltipProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}
