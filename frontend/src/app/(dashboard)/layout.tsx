import { AppNav } from "@/components/app-nav";

/**
 * Dashboard shell.
 *
 * `(dashboard)` ek ROUTE GROUP hai — bracket-less parentheses ka matlab hai ke
 * yeh URL mein nahi aata. To `/vision/live` hi rehta hai, `/dashboard/vision/live`
 * nahi. Faida: saare authenticated/app pages ek shared shell (nav, aur aage
 * chal ke auth guard) ke andar aa jate hain bina URL kharab kiye, aur marketing
 * ya login pages is shell se bahar reh sakte hain.
 */
export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="flex min-h-full flex-col">
      <AppNav />
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 sm:py-8">
        {children}
      </main>
    </div>
  );
}
