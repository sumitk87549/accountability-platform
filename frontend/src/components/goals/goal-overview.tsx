"use client";

import { Loader2, Pencil, Route, Sparkles, Target } from "lucide-react";
import Link from "next/link";

import { EmptyState, ErrorState } from "@/components/feedback";
import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api";
import { ROUTES } from "@/lib/constants";
import { t } from "@/lib/i18n/messages/en";
import { formatDurationDays } from "@/lib/utils";
import { difficultyLabel } from "@/components/board/task-attributes";
import { useMyGoal } from "@/features/goals/hooks";
import type { Goal } from "@/features/goals/api";
import {
  useGenerateRoadmap,
  useMyRoadmap,
} from "@/features/roadmaps/hooks";

const LEVEL_LABEL_KEYS: Record<Goal["current_level"], string> = {
  BEGINNER: "onboarding.levelBeginner",
  INTERMEDIATE: "onboarding.levelIntermediate",
  ADVANCED: "onboarding.levelAdvanced",
};

const SLOT_LABEL_KEYS: Record<Goal["preferred_session_slot"], string> = {
  MORNING: "onboarding.slotMorning",
  AFTERNOON: "onboarding.slotAfternoon",
  EVENING: "onboarding.slotEvening",
  FLEXIBLE: "onboarding.slotFlexible",
};

const LANGUAGE_LABEL_KEYS: Record<Goal["preferred_language"], string> = {
  ENGLISH: "onboarding.languageEnglish",
  HINDI: "onboarding.languageHindi",
};

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div className="space-y-1">
      <dt className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
        {label}
      </dt>
      <dd className="text-sm font-medium">{value}</dd>
    </div>
  );
}

function GoalOverviewSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true" aria-label={t("common.loading")}>
      <div className="space-y-2">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-4 w-72 max-w-full" />
      </div>
      <Card>
        <CardHeader>
          <Skeleton className="h-6 w-40" />
          <Skeleton className="h-4 w-64 max-w-full" />
        </CardHeader>
        <CardContent>
          <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[0, 1, 2, 3, 4, 5].map((i) => (
              <div key={i} className="space-y-2">
                <Skeleton className="h-3 w-24" />
                <Skeleton className="h-4 w-32" />
              </div>
            ))}
          </dl>
        </CardContent>
      </Card>
    </div>
  );
}

function generateErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "ollama_unavailable") {
      return t("roadmap.errors.ollamaUnavailable");
    }
    if (error.code === "roadmap_generation_failed") {
      return t("roadmap.errors.generationFailed");
    }
  }
  return t("roadmap.errors.generic");
}

function RoadmapStatusCard() {
  const roadmapQuery = useMyRoadmap();
  const generate = useGenerateRoadmap();
  const roadmap = roadmapQuery.data ?? null;
  const outdated =
    roadmap?.status === "APPROVED" && roadmap.is_outdated === true;

  if (roadmapQuery.isLoading) {
    return (
      <Card aria-busy="true">
        <CardContent className="space-y-3 pt-6">
          <Skeleton className="h-5 w-32" />
          <Skeleton className="h-4 w-64 max-w-full" />
        </CardContent>
      </Card>
    );
  }

  const approved = roadmap?.status === "APPROVED";
  const hasRoadmap = roadmap !== null;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Route className="h-4 w-4 text-muted-foreground" aria-hidden />
          {t("goalPage.roadmapTitle")}
        </CardTitle>
        <CardDescription>
          {approved
            ? t("goalPage.roadmapApproved")
            : hasRoadmap
              ? t("goalPage.roadmapDraft")
              : t("goalPage.roadmapNone")}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {outdated && (
          <div className="rounded-md border border-warning/40 bg-warning/10 px-4 py-3">
            {generate.isPending ? (
              <div className="flex items-start gap-3" role="status">
                <Loader2
                  className="mt-0.5 h-5 w-5 shrink-0 animate-spin text-primary"
                  aria-hidden
                />
                <div>
                  <p className="text-sm font-medium">
                    {t("roadmap.generating")}
                  </p>
                  <p className="mt-1 text-sm text-muted-foreground">
                    {t("roadmap.generatingHint")}
                  </p>
                </div>
              </div>
            ) : (
              <>
                <p className="text-sm font-medium">
                  {t("goalPage.roadmapOutdatedTitle")}
                </p>
                <p className="mt-1 text-sm text-muted-foreground">
                  {t("goalPage.roadmapOutdatedBody")}
                </p>
              </>
            )}
            {generate.isError && (
              <p className="mt-2 text-sm text-destructive">
                {generateErrorMessage(generate.error)}
              </p>
            )}
            <Button
              className="mt-3"
              size="sm"
              onClick={() => {
                if (!generate.isPending) generate.mutate();
              }}
              disabled={generate.isPending}
            >
              {generate.isPending ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden />
              ) : (
                <Sparkles className="mr-2 h-4 w-4" aria-hidden />
              )}
              {generate.isPending
                ? t("roadmap.generating")
                : t("goalPage.regenerateRoadmap")}
            </Button>
          </div>
        )}
        {!generate.isPending && roadmap?.status === "DRAFT" && (
          <div className="rounded-md border px-4 py-3">
            <h3 className="text-sm font-semibold">
              {roadmap.draft.title || t("goalPage.roadmapDraft")}
            </h3>
            {roadmap.draft.summary && (
              <p className="mt-1 text-sm text-muted-foreground">
                {roadmap.draft.summary}
              </p>
            )}
            <Button asChild size="sm" className="mt-3">
              <Link href={ROUTES.roadmap}>{t("goalPage.reviewDraft")}</Link>
            </Button>
          </div>
        )}
        {hasRoadmap && !generate.isPending && (
          <Button asChild variant="outline" size="sm">
            <Link href={ROUTES.roadmap}>{t("goalPage.viewRoadmap")}</Link>
          </Button>
        )}
      </CardContent>
    </Card>
  );
}

export function GoalOverview() {
  const goalQuery = useMyGoal();
  const goal = goalQuery.data ?? null;

  if (goalQuery.isLoading) return <GoalOverviewSkeleton />;

  if (goalQuery.isError) {
    return (
      <ErrorState
        message={t("goalPage.loadError")}
        onRetry={() => goalQuery.refetch()}
        retrying={goalQuery.isFetching}
      />
    );
  }

  if (!goal) {
    return (
      <div className="space-y-6">
        <PageHeader title={t("goalPage.title")} description={t("goalPage.subtitle")} />
        <EmptyState
          title={t("goalPage.emptyTitle")}
          body={t("goalPage.emptyBody")}
          icon={Target}
          action={
            <Button asChild>
              <Link href={ROUTES.onboarding}>{t("goalPage.create")}</Link>
            </Button>
          }
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("goalPage.title")}
        description={t("goalPage.subtitle")}
        actions={
          <Button asChild variant="outline">
            <Link href={`${ROUTES.onboarding}?edit=1`}>
              <Pencil className="mr-2 h-4 w-4" aria-hidden />
              {t("goalPage.edit")}
            </Link>
          </Button>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>{goal.title}</CardTitle>
          <CardDescription>
            {goal.description || t("goalPage.noDescription")}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Field
              label={t("goalPage.fields.level")}
              value={t(LEVEL_LABEL_KEYS[goal.current_level])}
            />
            <Field
              label={t("goalPage.fields.minutes")}
              value={`${goal.daily_availability_minutes} ${t("goalPage.minutesValue")}`}
            />
            <Field
              label={t("goalPage.fields.duration")}
              value={formatDurationDays(goal.target_duration_days)}
            />
            <Field
              label={t("goalPage.fields.slot")}
              value={t(SLOT_LABEL_KEYS[goal.preferred_session_slot])}
            />
            <Field
              label={t("goalPage.fields.language")}
              value={t(LANGUAGE_LABEL_KEYS[goal.preferred_language])}
            />
            <Field
              label={t("goalPage.fields.taskMinutes")}
              value={`${goal.default_task_minutes ?? 30} ${t("goalPage.minutesValue")}`}
            />
            <Field
              label={t("goalPage.fields.taskDifficulty")}
              value={difficultyLabel(goal.default_task_difficulty ?? "MEDIUM")}
            />
            <Field
              label={t("goalPage.fields.status")}
              value={t(
                goal.status === "ACTIVE"
                  ? "goalPage.statusActive"
                  : "goalPage.statusDraft"
              )}
            />
          </dl>
        </CardContent>
      </Card>

      <RoadmapStatusCard />
    </div>
  );
}
