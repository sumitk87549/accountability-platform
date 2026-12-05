import type { Metadata } from "next";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { LandingPage } from "@/components/landing/landing-page";


export const instant = false; // dynamic auth-gated route: allows blocking data access under cacheComponents
export const metadata: Metadata = {
  title: "Stop starting over. Start finishing.",
  description:
    "AI-assisted, human-powered accountability for personal learning goals.",
};

export default async function Home() {
  const cookieStore = await cookies();
  if (cookieStore.has("sessionid")) redirect("/dashboard");
  return <LandingPage />;
}
