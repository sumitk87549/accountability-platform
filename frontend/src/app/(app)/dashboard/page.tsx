import { redirect } from "next/navigation";

import { CheckinSection } from "@/components/checkins/checkin-section";
import { PageHeader } from "@/components/page-header";
import { LearnerDashboard } from "@/components/dashboard/learner-dashboard";
import { getMeServer } from "@/lib/api-server";
import { homeForRole } from "@/lib/constants";
import { t } from "@/lib/i18n/messages/en";


export const instant = false; // dynamic auth-gated route: allows blocking data access under cacheComponents
export default async function DashboardPage() {
  const user = await getMeServer();
  if (!user) redirect("/login");
  if (user.role !== "USER") redirect(homeForRole(user.role));

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("dashboard.greeting")}
        description={t("dashboard.subtitle")}
      />
      <LearnerDashboard />
      <div id="daily-report" className="scroll-mt-6">
        <CheckinSection />
      </div>
    </div>
  );
}
