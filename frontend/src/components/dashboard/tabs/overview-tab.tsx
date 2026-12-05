"use client";

import Link from "next/link";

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
import { useMyGoal } from "@/features/goals/hooks";
import { useApprovedRoadmap } from "@/features/roadmaps/hooks";
import { useBoardTasks } from "@/features/tasks/hooks";
import { useTodayCheckin } from "@/features/checkins/hooks";
import { ROUTES } from "@/lib/constants";
import { t } from "@/lib/i18n/messages/en";
import {
  difficultyLabel,
  importanceDotClass,
  importanceLabel,
  taskCardChromeClass,
} from "@/components/board/task-attributes";
import { Clock } from "lucide-react";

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

export function OverviewTab() {
  const goal = useMyGoal();
  const roadmap = useApprovedRoadmap();
  const tasks = useBoardTasks();
  const todayCheckin = useTodayCheckin();

  if (goal.isLoading || roadmap.isLoading || tasks.isLoading || todayCheckin.isLoading) {
    return <LoadingCard lines={6} />;
  }

  if (goal.isError) return <ErrorCard onRetry={() => goal.refetch()} />;
  if (roadmap.isError) return <ErrorCard onRetry={() => roadmap.refetch()} />;
  if (tasks.isError) return <ErrorCard onRetry={() => tasks.refetch()} />;
  if (todayCheckin.isError) return <ErrorCard onRetry={() => todayCheckin.refetch()} />;

  const goalData = goal.data;
  const roadmapData = roadmap.data;
  const tasksData = tasks.data ?? [];
  const todayData = todayCheckin.data;

  const doneCount = tasksData.filter((t) => t.status === "DONE").length;
  const totalCount = tasksData.length;
  const progressPct = totalCount === 0 ? 0 : Math.round((doneCount / totalCount) * 100);

  const nextTask = tasksData.find((t) => t.status === "IN_PROGRESS") ||
                   tasksData.find((t) => t.status === "TODO");

  return (
    <div className="space-y-6">
      {/* Greeting and Goal Summary */}
      <Card>
        <CardHeader>
          <CardTitle className="text-xl">{t("dashboard.greeting")}</CardTitle>
          <p className="text-sm text-muted-foreground">{t("dashboard.subtitle")}</p>
        </CardHeader>
        <CardContent className="space-y-4">
          {goalData ? (
            <>
              <div>
                <h3 className="text-lg font-semibold">{goalData.title}</h3>
                {goalData.description && (
                  <p className="mt-1 line-clamp-2 text-sm text-muted-foreground">
                    {goalData.description}
                  </p>
                )}
              </div>
              <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
                <div>
                  <dt className="text-xs text-muted-foreground">{t("dashboard.goal.status")}</dt>
                  <dd className="font-medium">{goalData.status}</dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">{t("dashboard.goal.duration")}</dt>
                  <dd className="font-medium">
                    {goalData.target_duration_days} {t("dashboard.goal.days")}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">{t("dashboard.goal.level")}</dt>
                  <dd className="font-medium">{goalData.current_level}</dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">{t("dashboard.overview.roadmapStatus")}</dt>
                  <dd className="font-medium">
                    {roadmapData?.status === "APPROVED" ? (
                      <Badge variant="success">{t("roadmap.approvedBadge")}</Badge>
                    ) : roadmapData?.status === "DRAFT" ? (
                      <Badge variant="warning">{t("dashboard.overview.draft")}</Badge>
                    ) : (
                      <span className="text-muted-foreground">{t("dashboard.overview.noRoadmap")}</span>
                    )}
                  </dd>
                </div>
              </dl>
            </>
          ) : (
            <div className="space-y-3">
              <p className="text-sm font-medium">{t("dashboard.goal.emptyTitle")}</p>
              <p className="text-sm text-muted-foreground">{t("dashboard.goal.emptyBody")}</p>
              <Button asChild size="sm">
                <Link href={ROUTES.goal}>{t("dashboard.goal.cta")}</Link>
              </Button>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Progress and Next Task */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">{t("dashboard.progress.title")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {totalCount === 0 ? (
              <p className="text-sm text-muted-foreground">{t("dashboard.progress.emptyBody")}</p>
            ) : (
              <>
                <div
                  className="h-2 w-full overflow-hidden rounded-full bg-muted"
                  role="progressbar"
                  aria-valuenow={progressPct}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-label={t("dashboard.progress.percent")}
                >
                  <div
                    className="h-full rounded-full bg-primary transition-all"
                    style={{ width: `${progressPct}%` }}
                  />
                </div>
                <p className="text-sm">
                  <span className="font-medium">{progressPct}%</span>{" "}
                  <span className="text-muted-foreground">{t("dashboard.progress.percent")}</span>
                </p>
                <p className="text-xs text-muted-foreground">
                  {doneCount} {t("dashboard.progress.done")} / {totalCount} {t("dashboard.progress.total")}
                </p>
              </>
            )}
          </CardContent>
        </Card>

        <Card className={nextTask ? taskCardChromeClass(nextTask.importance, nextTask.difficulty) : undefined}>
          <CardHeader>
            <CardTitle className="text-base">{t("dashboard.overview.nextTask")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {nextTask ? (
              <>
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-medium">{nextTask.title}</p>
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-border/70 bg-muted/60 px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${importanceDotClass(nextTask.importance)}`}
                        aria-hidden="true"
                      />
                      {importanceLabel(nextTask.importance)}
                    </span>
                    <span className="inline-flex items-center rounded-full border border-border/70 px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
                      {difficultyLabel(nextTask.difficulty)}
                    </span>
                  </div>
                  <p className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-muted-foreground">
                    <span>
                      {nextTask.sprint_title} · {t("dashboard.focus.day")} {nextTask.day}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3" aria-hidden="true" />
                      {nextTask.estimated_minutes} {t("dashboard.focus.minutes")}
                    </span>
                  </p>
                </div>
                <Button asChild variant="outline" size="sm">
                  <Link href={ROUTES.board}>{t("dashboard.focus.boardCta")}</Link>
                </Button>
              </>
            ) : (
              <p className="text-sm text-muted-foreground">{t("dashboard.focus.empty")}</p>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Today's Check-in Status */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("dashboard.checkin.title")}</CardTitle>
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
    </div>
  );
}
