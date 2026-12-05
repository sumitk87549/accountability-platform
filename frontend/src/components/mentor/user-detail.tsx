"use client";

import Link from "next/link";

import { ErrorState } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { FollowUpsCard } from "@/components/mentor/follow-ups";
import { useAssignedUser } from "@/features/mentor/hooks";
import { useRouter } from "next/navigation";
import { t } from "@/lib/i18n/messages/en";

export function MentorUserDetail({ userId }: { userId: string }) {
  const router = useRouter();
  const detail = useAssignedUser(userId);

  if (detail.isLoading) {
    return (
      <Card aria-busy="true" aria-label={t("common.loading")}>
        <CardContent className="space-y-3 py-6">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-16 w-full" />
          ))}
        </CardContent>
      </Card>
    );
  }
  if (detail.isError || !detail.data) {
    return (
      <ErrorState
        message={t("pacePartner.detail.loadError")}
        onRetry={() => detail.refetch()}
        retrying={detail.isFetching}
      />
    );
  }

  const { user, goal, roadmap, recent_checkins, active_tasks } = detail.data;

  return (
    <div className="space-y-6">
      <div>
        <Link
          href="/mentor"
          className="text-sm text-muted-foreground underline-offset-4 hover:underline"
        >
          {t("pacePartner.detail.back")}
        </Link>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight">
          {[user.first_name, user.last_name].filter(Boolean).join(" ") ||
            user.email}
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">{user.email}</p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              {t("pacePartner.detail.goalTitle")}
            </CardTitle>
          </CardHeader>
          <CardContent>
            {goal ? (
              <div className="space-y-1 text-sm">
                <p className="font-medium">{goal.title}</p>
                {goal.description && (
                  <p className="text-muted-foreground">{goal.description}</p>
                )}
                <p className="text-xs text-muted-foreground">
                  {goal.current_level} · {goal.daily_availability_minutes} min/day
                </p>
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">
                {t("pacePartner.noGoal")}
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              {t("pacePartner.detail.roadmapTitle")}
            </CardTitle>
          </CardHeader>
          <CardContent>
            {roadmap ? (
              <div className="space-y-1 text-sm">
                <p className="font-medium">
                  {roadmap.title || t("pacePartner.detail.roadmapTitle")}
                </p>
                {roadmap.summary && (
                  <p className="text-muted-foreground">{roadmap.summary}</p>
                )}
                <p className="text-xs text-muted-foreground">
                  {roadmap.sprint_count} {t("pacePartner.detail.sprints")} ·{" "}
                  {roadmap.done_tasks}/{roadmap.total_tasks}{" "}
                  {t("pacePartner.detail.done")}
                </p>
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">
                {t("pacePartner.detail.noRoadmap")}
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            {t("pacePartner.detail.activeTasksTitle")}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {active_tasks.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              {t("pacePartner.detail.activeTasksEmpty")}
            </p>
          ) : (
            <ul className="divide-y divide-border">
              {active_tasks.map((task) => (
                <li key={task.id} className="py-3 first:pt-0 last:pb-0">
                  <div className="min-w-0">
                    <p className="text-sm font-medium">{task.title}</p>
                    <p className="text-xs text-muted-foreground">
                      {task.sprint_title} · {t("board.day")} {task.day} ·{" "}
                      {task.estimated_minutes} {t("board.minutes")}
                    </p>
                    {task.acceptance_criteria && (
                      <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">
                        {t("board.acceptanceLabel")}: {task.acceptance_criteria}
                      </p>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      <FollowUpsCard userId={userId} />
  <Card>
    <CardHeader>
      <CardTitle className="text-base">{t("pacePartner.detail.chatTitle")}</CardTitle>
    </CardHeader>
    <CardContent>
      <Link
        href="/chat"
        className="w-full justify-center"
        onClick={() => router.push("/chat")}
      >
        <Button size="sm">{t("pacePartner.chatOpen")}</Button>
      </Link>
    </CardContent>
  </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            {t("pacePartner.detail.checkinsTitle")}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {recent_checkins.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              {t("pacePartner.detail.checkinsEmpty")}
            </p>
          ) : (
            <ul className="divide-y divide-border">
              {recent_checkins.map((c) => (
                <li key={c.id} className="py-3 first:pt-0 last:pb-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium">{c.report_date}</span>
                    {c.blockers && (
                      <span className="text-xs text-warning">
                        {t("pacePartner.detail.blockers")}
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {t("pacePartner.detail.yesterday")}: {c.yesterday_accomplishments}
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {t("pacePartner.detail.today")}: {c.today_plan}
                  </p>
                  {c.proof_url && (
                    <a
                      href={c.proof_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="mt-1 inline-block text-xs text-primary underline-offset-4 hover:underline"
                    >
                      {t("checkin.viewProof")}
                    </a>
                  )}
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
