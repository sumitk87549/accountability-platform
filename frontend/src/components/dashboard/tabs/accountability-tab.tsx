"use client";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/feedback";
import { useMe } from "@/features/auth/hooks";
import { useCheckins, useTodayCheckin } from "@/features/checkins/hooks";
import { t } from "@/lib/i18n/messages/en";

function LoadingCard({ lines = 3 }: { lines?: number }) {
  return (
    <Card aria-busy="true" aria-label={t("common.loading")}>
      <CardHeader>
        <Skeleton className="h-5 w-32" />
      </CardHeader>
      <CardContent className="space-y-3">
        {Array.from({ length: lines }).map((_, i) => (
          <Skeleton key={i} className="h-4 w-full" />
        ))}
      </CardContent>
    </Card>
  );
}

function ErrorCard({
  message = t("common.error"),
  onRetry,
  retrying,
}: {
  message?: string;
  onRetry: () => void;
  retrying?: boolean;
}) {
  return <ErrorState message={message} onRetry={onRetry} retrying={retrying} />;
}

export function AccountabilityTab() {
  const me = useMe();
  const todayCheckin = useTodayCheckin();
  const checkins = useCheckins();

  if (me.isLoading || todayCheckin.isLoading || checkins.isLoading) {
    return <LoadingCard lines={6} />;
  }

  if (me.isError) return <ErrorCard onRetry={() => me.refetch()} />;
  if (todayCheckin.isError) return <ErrorCard onRetry={() => todayCheckin.refetch()} />;
  if (checkins.isError) return <ErrorCard onRetry={() => checkins.refetch()} />;

  const meData = me.data;
  const pacePartner = meData?.mentor ?? null;
  const todayData = todayCheckin.data;
  const checkinsData = checkins.data ?? [];

  const recentCheckins = checkinsData.slice(0, 5);
  const currentBlockers = todayData?.blockers?.trim() || "";

  return (
    <div className="space-y-6">
      {/* Pace Partner Info */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("dashboard.pacePartner.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {pacePartner ? (
            <>
              <div className="flex items-center gap-2">
                <p className="text-sm font-medium">{pacePartner.name}</p>
                <Badge variant="default">{t("dashboard.pacePartner.assigned")}</Badge>
              </div>
              <p className="text-xs text-muted-foreground">{pacePartner.email}</p>
              <p className="text-xs text-muted-foreground">
                {t("dashboard.pacePartner.since")}{" "}
                {new Date(pacePartner.assigned_at).toLocaleDateString()}
              </p>
            </>
          ) : (
            <p className="text-sm text-muted-foreground">{t("dashboard.pacePartner.unassigned")}</p>
          )}
        </CardContent>
      </Card>

      {/* Daily Check-in Status */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("dashboard.pacePartner.dailyCheckin")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {todayData ? (
            <div className="flex items-center gap-2">
              <Badge variant="success">{t("dashboard.checkin.submitted")}</Badge>
              <span className="text-xs text-muted-foreground">{todayData.report_date}</span>
            </div>
          ) : (
            <div className="flex items-center gap-3">
              <p className="text-sm text-muted-foreground">{t("dashboard.checkin.pending")}</p>
              <Button asChild size="sm">
                <a href="#daily-report">{t("dashboard.checkin.submitCta")}</a>
              </Button>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Current Blockers */}
      {currentBlockers && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">{t("dashboard.pacePartner.blockers")}</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-warning">{currentBlockers}</p>
          </CardContent>
        </Card>
      )}

      {/* Recent Check-ins */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("dashboard.pacePartner.recentCheckins")}</CardTitle>
        </CardHeader>
        <CardContent>
          {recentCheckins.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("checkin.historyEmpty")}</p>
          ) : (
            <ul className="divide-y divide-border">
              {recentCheckins.map((checkin) => (
                <li key={checkin.id} className="py-3 first:pt-0 last:pb-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium">{checkin.report_date}</span>
                    <span className="text-xs text-muted-foreground">
                      {checkin.yesterday_accomplishments.slice(0, 60)}
                      {checkin.yesterday_accomplishments.length > 60 ? "…" : ""}
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
