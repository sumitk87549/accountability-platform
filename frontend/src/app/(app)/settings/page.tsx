import type { Metadata } from "next";

import { PageHeader } from "@/components/page-header";
import { NotificationPreferences } from "@/components/settings/notification-preferences";
import { t } from "@/lib/i18n/messages/en";

export const metadata: Metadata = { title: t("nav.settings") };

export const instant = false; // dynamic auth-gated route: allows blocking data access under cacheComponents

export default function SettingsPage() {
  return (
    <div className="space-y-6">
      <PageHeader title={t("settings.title")} description={t("settings.subtitle")} />
      <NotificationPreferences />
    </div>
  );
}
