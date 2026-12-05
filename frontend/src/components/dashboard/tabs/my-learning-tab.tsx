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
import { ROUTES } from "@/lib/constants";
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

export function MyLearningTab() {
  const goal = useMyGoal();
  const roadmap = useApprovedRoadmap();
  const tasks = useBoardTasks();

  if (goal.isLoading || roadmap.isLoading || tasks.isLoading) {
    return <LoadingCard lines={6} />;
  }

  if (goal.isError) return <ErrorCard onRetry={() => goal.refetch()} />;
  if (roadmap.isError) return <ErrorCard onRetry={() => roadmap.refetch()} />;
  if (tasks.isError) return <ErrorCard onRetry={() => tasks.refetch()} />;

  const goalData = goal.data;
  const roadmapData = roadmap.data;
  const tasksData = tasks.data ?? [];

  const doneCount = tasksData.filter((t) => t.status === "DONE").length;
  const inProgressCount = tasksData.filter((t) => t.status === "IN_PROGRESS").length;
  const todoCount = tasksData.filter((t) => t.status === "TODO").length;
  const totalCount = tasksData.length;
  const progressPct = totalCount === 0 ? 0 : Math.round((doneCount / totalCount) * 100);

  // Find current sprint (first sprint with tasks not all done)
  const currentSprint = roadmapData?.sprints.find((sprint) => {
    const sprintTasks = tasksData.filter((t) => t.sprint === sprint.id);
    return sprintTasks.some((t) => t.status !== "DONE");
  }) || roadmapData?.sprints[0];

  const sprintTasks = currentSprint
    ? tasksData.filter((t) => t.sprint === currentSprint.id)
    : [];
  const sprintDone = sprintTasks.filter((t) => t.status === "DONE").length;
  const sprintTotal = sprintTasks.length;
  const sprintPct = sprintTotal === 0 ? 0 : Math.round((sprintDone / sprintTotal) * 100);

  return (
    <div className="space-y-6">
      {/* Goal Summary */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("dashboard.goal.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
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
                  <dt className="text-xs text-muted-foreground">{t("dashboard.learning.roadmapStatus")}</dt>
                  <dd className="font-medium">
                    {roadmapData?.status === "APPROVED" ? (
                      <Badge variant="success">{t("roadmap.approvedBadge")}</Badge>
                    ) : roadmapData?.status === "DRAFT" ? (
                      <Badge variant="warning">{t("dashboard.learning.draft")}</Badge>
                    ) : (
                      <span className="text-muted-foreground">{t("dashboard.learning.noRoadmap")}</span>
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

      {/* Roadmap Progress */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("dashboard.learning.roadmapProgress")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {totalCount === 0 ? (
            <div className="space-y-3">
              <p className="text-sm text-muted-foreground">{t("dashboard.progress.emptyBody")}</p>
              <Button asChild variant="outline" size="sm">
                <Link href={ROUTES.roadmap}>{t("dashboard.progress.cta")}</Link>
              </Button>
            </div>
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
              <dl className="grid grid-cols-3 gap-2 text-center text-sm">
                <div>
                  <dt className="text-xs text-muted-foreground">{t("dashboard.progress.todo")}</dt>
                  <dd className="font-medium tabular-nums">{todoCount}</dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">{t("dashboard.progress.inProgress")}</dt>
                  <dd className="font-medium tabular-nums">{inProgressCount}</dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">{t("dashboard.progress.done")}</dt>
                  <dd className="font-medium tabular-nums">{doneCount}</dd>
                </div>
              </dl>
            </>
          )}
        </CardContent>
      </Card>

      {/* Current Sprint */}
      {currentSprint && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              {t("dashboard.learning.currentSprint")} {currentSprint.order}
            </CardTitle>
            <p className="text-sm text-muted-foreground">{currentSprint.title}</p>
          </CardHeader>
          <CardContent className="space-y-3">
            <div
              className="h-2 w-full overflow-hidden rounded-full bg-muted"
              role="progressbar"
              aria-valuenow={sprintPct}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label={t("dashboard.learning.sprintProgress")}
            >
              <div
                className="h-full rounded-full bg-primary transition-all"
                style={{ width: `${sprintPct}%` }}
              />
            </div>
            <p className="text-sm">
              <span className="font-medium">{sprintPct}%</span>{" "}
              <span className="text-muted-foreground">{t("dashboard.learning.sprintProgress")}</span>
            </p>
            <p className="text-xs text-muted-foreground">
              {sprintDone} {t("dashboard.progress.done")} / {sprintTotal} {t("dashboard.progress.total")}
            </p>
          </CardContent>
        </Card>
      )}

      {/* Navigation */}
      <div className="flex flex-wrap gap-2">
        <Button asChild variant="outline" size="sm">
          <Link href={ROUTES.roadmap}>{t("dashboard.learning.viewRoadmap")}</Link>
        </Button>
        <Button asChild variant="outline" size="sm">
          <Link href={ROUTES.board}>{t("dashboard.learning.viewBoard")}</Link>
        </Button>
      </div>
    </div>
  );
}
