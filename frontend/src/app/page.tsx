import { redirect } from "next/navigation";

/**
 * Root — abhi vision par bhej deta hai, jo iklauti ready vertical hai.
 *
 * Jab RAG/agents aa jayenge, yeh ek asli overview page ban jayega. Tab tak
 * khaali landing dikhane se behtar hai user ko seedha kaam ki jagah le jana.
 */
export default function HomePage() {
  redirect("/vision/live");
}
