import { redirect } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { getMeServer } from "@/lib/api-server";


export const instant = false; // dynamic auth-gated route: allows blocking data access under cacheComponents
export default async function AppLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const user = await getMeServer();
  if (!user) redirect("/login");

  return <AppShell user={user}>{children}</AppShell>;
}
