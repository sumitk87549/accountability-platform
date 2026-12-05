"use client";

import Link from "next/link";
import { useState } from "react";

import { ErrorStateBody } from "@/components/feedback";
import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useActiveTasks,
  useAssignedUsers,
  useDashboardSummary,
} from "@/features/mentor/hooks";
import type { AccountabilityFilter, AssignedUser } from "@/features/mentor/api";
import { t } from "@/lib/i18n/messages/en";
import { cn } from "@/lib/utils";

const FILTERS: { value: AccountabilityFilter; label: string }[] = [
  { value: "all", label: "pacePartner.filters.all" },
  { value: "reported", label: "pacePartner.filters.reported" },
  { value: "pending", label: "pacePartner.filters.pending" },
  { value: "blockers", label: "pacePartner.filters.blockers" },
  { value: "attention", label: "pacePartner.filters.attention" },
];

const REASON_KEYS: Record<string, string> = {
  missed_today_report: "pacePartner.list.reasons.missed_today_report",
  reported_blockers: "pacePartner.list.reasons.reported_blockers",
  no_recent_checkin: "pacePartner.list.reasons.no_recent_checkin",
  no_recent_task_progress: "pacePartner.list.reasons.no_recent_task_progress",
};

function reasonLabel(reason: string): string {
  const key = REASON_KEYS[reason];
  if (!key) return reason;
  const label = t(key);
  return label === key ? reason : label;
}

function SummaryCards() {
  const summary = useDashboardSummary();

  if (summary.isLoading) {
    return (
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {[0, 1, 2, 3, 4].map((i) => (
          <Skeleton key={i} className="h-24 w-full" />
        ))}
      </div>
    );
  }
  if (summary.isError || !summary.data) {
    return (
      <Card>
        <CardContent>
          <ErrorStateBody
            message={t("pacePartner.summary.loadError")}
            onRetry={() => summary.refetch()}
            retrying={summary.isFetching}
          />
        </CardContent>
      </Card>
    );
  }

  const cards = [
    { label: t("pacePartner.summary.learners"), value: summary.data.total_learners },
    {
      label: t("pacePartner.summary.submittedToday"),
      value: summary.data.reports_submitted_today,
    },
    {
      label: t("pacePartner.summary.pendingToday"),
      value: summary.data.reports_pending_today,
    },
    {
      label: t("pacePartner.summary.blockers"),
      value: summary.data.learners_with_blockers,
    },
    {
      label: t("pacePartner.summary.needsAttention"),
      value: summary.data.learners_needing_attention,
      highlight: summary.data.learners_needing_attention > 0,
    },
  ];

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
      {cards.map((card) => (
        <Card
          key={card.label}
          className={cn(
            card.highlight && "border-warning/60",
          )}
        >
          <CardContent className="py-4">
            <p className="text-2xl font-semibold tabular-nums">
              {card.value}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">{card.label}</p>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function LearnerRow({ learner }: { learner: AssignedUser }) {
  const name =
    [learner.first_name, learner.last_name].filter(Boolean).join(" ") ||
    learner.email;
  const checkin = learner.today_checkin;

  return (
    <li className="py-4 first:pt-0 last:pb-0">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              href={`/mentor/users/${learner.id}`}
              className="text-sm font-medium text-primary underline-offset-4 hover:underline"
            >
              {name}
            </Link>
            <span className="truncate text-xs text-muted-foreground">
              {learner.goal_title ?? t("pacePartner.noGoal")}
            </span>
          </div>

          <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
            <Badge
              variant={learner.today_status === "submitted" ? "success" : "secondary"}
            >
              {learner.today_status === "submitted"
                ? t("pacePartner.list.todaySubmitted")
                : t("pacePartner.list.todayPending")}
            </Badge>
            {learner.needs_attention && (
              <Badge variant="warning" title={learner.attention_reasons.map(reasonLabel).join(" · ")}>
                {t("pacePartner.list.needsAttention")}
              </Badge>
            )}
            {checkin?.blockers.trim() && (
              <Badge variant="warning">{t("pacePartner.list.blockers")}</Badge>
            )}
          </div>

          {learner.needs_attention && learner.attention_reasons.length > 0 && (
            <ul className="mt-2 space-y-0.5 text-xs text-muted-foreground">
              {learner.attention_reasons.map((reason) => (
                <li key={reason}>• {reasonLabel(reason)}</li>
              ))}
            </ul>
          )}

          {checkin && (
            <div className="mt-2 space-y-1 text-xs text-muted-foreground">
              <p className="line-clamp-2">
                <span className="font-medium text-foreground">
                  {t("pacePartner.list.accomplishments")}:
                </span>{" "}
                {checkin.yesterday_accomplishments}
              </p>
              <p className="line-clamp-2">
                <span className="font-medium text-foreground">
                  {t("pacePartner.list.plan")}:
                </span>{" "}
                {checkin.today_plan}
              </p>
              {checkin.blockers.trim() && (
                <p className="line-clamp-2 text-warning">
                  <span className="font-medium">{t("pacePartner.list.blockers")}:</span>{" "}
                  {checkin.blockers}
                </p>
              )}
            </div>
          )}

          <p className="mt-2 text-xs text-muted-foreground">
            {t("pacePartner.list.progress")}:{" "}
            {learner.tasks_todo} {t("pacePartner.list.todo")} ·{" "}
            {learner.tasks_in_progress} {t("pacePartner.list.inProgress")} ·{" "}
            {learner.tasks_done} {t("pacePartner.list.done")} ·{" "}
            {t("pacePartner.list.lastActivity")}:{" "}
            {learner.last_activity_at
              ? new Date(learner.last_activity_at).toLocaleDateString()
              : t("pacePartner.never")}
          </p>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <Button asChild variant="outline" size="sm">
            <Link href={`/board?learner=${learner.id}`}>{t("pacePartner.openBoard")}</Link>
          </Button>
        </div>
      </div>
    </li>
  );
}

export function MentorDashboard() {
  const [filter, setFilter] = useState<AccountabilityFilter>("all");
  const learners = useAssignedUsers(filter);
  const activeTasks = useActiveTasks();

  const learnersData = learners.data?.results ?? [];
  const taskData = activeTasks.data?.results ?? [];

  return (
    <div className="space-y-6">
      <PageHeader title={t("pacePartner.title")} description={t("pacePartner.subtitle")} />

      <SummaryCards />

      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("pacePartner.assignedTitle")}</CardTitle>
        </CardHeader>
        <CardContent>
          <div
            className="mb-4 flex flex-wrap gap-2"
            role="group"
            aria-label={t("pacePartner.assignedTitle")}
          >
            {FILTERS.map((f) => (
              <button
                key={f.value}
                type="button"
                onClick={() => setFilter(f.value)}
                aria-pressed={filter === f.value}
                className={cn(
                  "min-h-11 rounded-full border px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
                  filter === f.value
                    ? "border-primary bg-primary/10 text-primary"
                    : "border-border text-muted-foreground hover:bg-muted hover:text-foreground",
                )}
              >
                {t(f.label)}
              </button>
            ))}
          </div>

          {learners.isLoading ? (
            <div className="space-y-3">
              <Skeleton className="h-20 w-full" />
              <Skeleton className="h-20 w-full" />
            </div>
          ) : learners.isError ? (
            <ErrorStateBody
              message={t("pacePartner.assignedLoadError")}
              onRetry={() => learners.refetch()}
              retrying={learners.isFetching}
            />
          ) : learnersData.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              {filter === "all"
                ? t("pacePartner.assignedEmpty")
                : t("pacePartner.list.noMatches")}
            </p>
          ) : (
            <ul className="divide-y divide-border">
              {learnersData.map((u) => (
                <LearnerRow key={u.id} learner={u} />
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("pacePartner.activeTitle")}</CardTitle>
        </CardHeader>
        <CardContent>
          {activeTasks.isLoading ? (
            <div className="space-y-3">
              <Skeleton className="h-16 w-full" />
              <Skeleton className="h-16 w-full" />
            </div>
          ) : activeTasks.isError ? (
            <ErrorStateBody
              message={t("pacePartner.activeLoadError")}
              onRetry={() => activeTasks.refetch()}
              retrying={activeTasks.isFetching}
            />
          ) : taskData.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              {t("pacePartner.activeEmpty")}
            </p>
          ) : (
            <ul className="divide-y divide-border">
              {taskData.map((task) => (
                <li key={task.id} className="py-3 first:pt-0 last:pb-0">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-sm font-medium">{task.title}</p>
                      <p className="text-xs text-muted-foreground">
                        {task.owner_email} · {task.sprint_title} ·{" "}
                        {t("board.day")} {task.day} · {task.estimated_minutes}{" "}
                        {t("board.minutes")}
                      </p>
                      {task.acceptance_criteria && (
                        <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">
                          {t("board.acceptanceLabel")}:{" "}
                          {task.acceptance_criteria}
                        </p>
                      )}
                    </div>
                    <Link
                      href={`/mentor/users/${task.owner_id}`}
                      className="text-xs text-primary underline-offset-4 hover:underline"
                    >
                      {t("pacePartner.viewLearner")}
                    </Link>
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
