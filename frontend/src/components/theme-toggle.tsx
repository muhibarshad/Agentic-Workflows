"use client";

import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { useSyncExternalStore } from "react";

import { Button } from "@/components/ui/button";

/**
 * Server ko user ka theme nahi pata, isliye pehle render par icon choose
 * karna hydration mismatch deta hai — mount hone tak placeholder dikhate hain.
 *
 * Yeh `useSyncExternalStore` se karte hain, `useEffect`+`setState` se nahi:
 * woh ek cascading re-render trigger karta hai (aur React Compiler ka
 * set-state-in-effect rule usay pakarta hai). Yeh hook exactly isi kaam ke
 * liye bana hai — server par `false`, client par `true`, bina extra render ke.
 */
const emptySubscribe = () => () => {};
const useIsMounted = () =>
  useSyncExternalStore(
    emptySubscribe,
    () => true, // client snapshot
    () => false, // server snapshot
  );

export function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  const mounted = useIsMounted();

  if (!mounted) {
    return <Button variant="ghost" size="icon" className="size-9" disabled />;
  }

  const isDark = resolvedTheme === "dark";

  return (
    <Button
      variant="ghost"
      size="icon"
      className="size-9"
      onClick={() => setTheme(isDark ? "light" : "dark")}
      aria-label={isDark ? "Switch to light theme" : "Switch to dark theme"}
    >
      {isDark ? <Sun className="size-4" /> : <Moon className="size-4" />}
    </Button>
  );
}
