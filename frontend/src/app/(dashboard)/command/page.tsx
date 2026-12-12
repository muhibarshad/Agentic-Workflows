import type { Metadata } from "next";

import { CommandView } from "./view";

export const metadata: Metadata = { title: "Command center" };

export default function Page() {
  return <CommandView />;
}
