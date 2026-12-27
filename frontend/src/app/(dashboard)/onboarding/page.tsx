import type { Metadata } from "next";

import { OnboardingView } from "./view";

export const metadata: Metadata = { title: "Setup" };

export default function Page() {
  return <OnboardingView />;
}
