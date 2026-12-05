import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { LearnerBoard } from "@/components/board/learner-board";
import { getMeServer } from "@/lib/api-server";
import { t } from "@/lib/i18n/messages/en";

export const metadata: Metadata = { title: t("board.title") };

export const instant = false; // dynamic auth-gated route: allows blocking data access under cacheComponents

export default async function BoardPage({
  searchParams,
}: {
  searchParams: Promise<{ learner?: string }>;
}) {
  const user = await getMeServer();
  if (!user) redirect("/login");

  const { learner } = await searchParams;
  return <LearnerBoard role={user.role} learnerId={learner} />;
}
