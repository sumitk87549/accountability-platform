import type { Metadata } from "next";

import { GoalOnboarding } from "@/components/goals/goal-onboarding-form";
import { t } from "@/lib/i18n/messages/en";

export const metadata: Metadata = { title: t("nav.goal") };

export const instant = false; // dynamic auth-gated route: allows blocking data access under cacheComponents

export default async function OnboardingPage({
  searchParams,
}: {
  searchParams: Promise<{ edit?: string }>;
}) {
  const { edit } = await searchParams;
  return <GoalOnboarding editRequested={edit === "1"} />;
}
