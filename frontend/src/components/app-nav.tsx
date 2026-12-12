"use client";

import {
  Activity,
  BadgeCheck,
  Bot,
  Eye,
  Gauge,
  LifeBuoy,
  LogOut,
  Megaphone,
  Package,
  Rocket,
  Settings,
  ShieldCheck,
  Users,
  Workflow,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { ThemeToggle } from "@/components/theme-toggle";
import { cn } from "@/lib/utils";

/**
 * Primary navigation. Adding a section is one array entry.
 */
const NAV_ITEMS = [
  { href: "/overview", label: "Overview", icon: Gauge },
  { href: "/command", label: "Command", icon: Bot },
  { href: "/workflows", label: "Workflows", icon: Workflow },
  { href: "/approvals", label: "Approvals", icon: BadgeCheck },
  { href: "/catalog", label: "Catalog", icon: Package },
  { href: "/leads", label: "Leads", icon: Users },
  { href: "/campaigns", label: "Campaigns", icon: Megaphone },
  { href: "/support", label: "Support", icon: LifeBuoy },
  { href: "/governance", label: "Governance", icon: ShieldCheck },
  { href: "/onboarding", label: "Setup", icon: Rocket },
  { href: "/settings", label: "Settings", icon: Settings },
  { href: "/vision/live", label: "Vision", icon: Eye },
] as const;

export function AppNav() {
  const pathname = usePathname();
  const router = useRouter();

  async function logout() {
    await fetch("/api/session/logout", { method: "POST" });
    router.replace("/login");
    router.refresh();
  }

  return (
    <header className="sticky top-0 z-40 border-b bg-background/80 backdrop-blur">
      <div className="mx-auto flex h-14 w-full max-w-7xl items-center gap-4 px-4 sm:px-6">
        <Link href="/overview" className="flex items-center gap-2 font-semibold tracking-tight">
          <Activity className="size-4 text-primary" />
          AetherOS
        </Link>

        <nav className="flex flex-1 items-center gap-0.5 overflow-x-auto">
          {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
            const root = "/" + href.split("/")[1];
            const isActive = pathname.startsWith(root);
            return (
              <Link
                key={href}
                href={href}
                className={cn(
                  "flex shrink-0 items-center gap-1.5 rounded-md px-2.5 py-1.5 text-sm transition-colors",
                  isActive
                    ? "bg-accent font-medium text-accent-foreground"
                    : "text-muted-foreground hover:bg-accent/50 hover:text-foreground",
                )}
              >
                <Icon className="size-4" />
                <span className="hidden lg:inline">{label}</span>
              </Link>
            );
          })}
        </nav>

        <ThemeToggle />
        <button
          type="button"
          onClick={logout}
          title="Sign out"
          className="rounded-md p-1.5 text-muted-foreground hover:bg-accent hover:text-foreground"
        >
          <LogOut className="size-4" />
        </button>
      </div>
    </header>
  );
}
