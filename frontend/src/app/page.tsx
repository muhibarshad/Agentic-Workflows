import { redirect } from "next/navigation";

/** Root → AetherOS overview (the proxy sends signed-out users to /login). */
export default function HomePage() {
  redirect("/overview");
}
