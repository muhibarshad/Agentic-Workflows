"use client";

import { Bot, Eye, FileText } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { ThemeToggle } from "@/components/theme-toggle";
import { cn } from "@/lib/utils";

/**
 * Primary navigation.
 *
 * Har vertical (vision / rag / agents) ka apna entry point hai. Nayi vertical
 * add karna ek array entry hai — nav ka structure nahi badalta.
 *
 * `disabled` un routes ke liye hai jo abhi nahi bane: unhein dikhana batata
 * hai ke platform kis taraf ja raha hai, aur dead links se bachata hai.
 */
const NAV_ITEMS = [
  {
    href: "/vision/live",
    /** Active-state ka root — vertical ke andar kisi bhi nested route par highlight rahe. */
    segment: "/vision",
    label: "Vision",
    icon: Eye,
    disabled: false,
  },
  { href: "/rag", segment: "/rag", label: "Documents", icon: FileText, disabled: true },
  { href: "/agents", segment: "/agents", label: "Agents", icon: Bot, disabled: true },
] as const;

export function AppNav() {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-40 border-b bg-background/80 backdrop-blur">
      <div className="mx-auto flex h-14 w-full max-w-7xl items-center gap-6 px-4 sm:px-6">
        <Link href="/" className="font-semibold tracking-tight">
          RAG Docs
        </Link>

        <nav className="flex flex-1 items-center gap-1">
          {NAV_ITEMS.map(({ href, segment, label, icon: Icon, disabled }) => {
            const isActive = pathname.startsWith(segment);

            if (disabled) {
              return (
                <span
                  key={href}
                  className="flex cursor-not-allowed items-center gap-2 rounded-md px-3 py-1.5 text-sm text-muted-foreground/50"
                  title="Coming soon"
                >
                  <Icon className="size-4" />
                  {label}
                </span>
              );
            }

            return (
              <Link
                key={href}
                href={href}
                className={cn(
                  "flex items-center gap-2 rounded-md px-3 py-1.5 text-sm transition-colors",
                  isActive
                    ? "bg-accent font-medium text-accent-foreground"
                    : "text-muted-foreground hover:bg-accent/50 hover:text-foreground",
                )}
              >
                <Icon className="size-4" />
                {label}
              </Link>
            );
          })}
        </nav>

        <ThemeToggle />
      </div>
    </header>
  );
}
