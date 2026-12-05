import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { RoadmapPage } from "@/components/roadmaps/roadmap-page";
import { getMeServer } from "@/lib/api-server";
import { homeForRole } from "@/lib/constants";
import { t } from "@/lib/i18n/messages/en";

export const metadata: Metadata = { title: t("roadmapPage.title") };

export const instant = false; // dynamic auth-gated route: allows blocking data access under cacheComponents

export default async function RoadmapRoutePage() {
  const user = await getMeServer();
  if (!user) redirect("/login");
  if (user.role !== "USER") redirect(homeForRole(user.role));

  return <RoadmapPage />;
}
