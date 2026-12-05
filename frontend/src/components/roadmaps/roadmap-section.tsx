"use client";

import { Sparkles } from "lucide-react";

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
import { t } from "@/lib/i18n/messages/en";
import type {
  Roadmap,
  RoadmapDraftSprint,
  RoadmapDraftTask,
  RoadmapTaskRead,
  SprintRead,
} from "@/features/roadmaps/api";
import {
  useApproveRoadmap,
  useDiscardRoadmap,
  useGenerateRoadmap,
} from "@/features/roadmaps/hooks";

export function roadmapErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "ollama_unavailable") {
      return t("roadmap.errors.ollamaUnavailable");
    }
    if (error.code === "roadmap_generation_failed") {
      return t("roadmap.errors.generationFailed");
    }
    if (error.code === "roadmap_already_approved") {
      return t("roadmap.errors.alreadyApproved");
    }
  }
  return t("roadmap.errors.generic");
}

function TaskRow({
  day,
  title,
  description,
  minutes,
  acceptance,
  dependsOn,
}: {
  day: number;
  title: string;
  description: string;
  minutes: number;
  acceptance: string;
  dependsOn?: number[];
}) {
  return (
    <li className="rounded-md border border-border bg-card p-3">
      <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
        <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
          {t("roadmap.day")} {day}
        </span>
        <span className="text-sm font-medium">{title}</span>
        <span className="text-xs text-muted-foreground">
          · {minutes} {t("roadmap.minutes")}
        </span>
      </div>
      {description && (
        <p className="mt-1 text-sm text-muted-foreground">{description}</p>
      )}
      {acceptance && (
        <p className="mt-1 text-xs text-muted-foreground">
          <span className="font-medium">{t("roadmap.acceptanceLabel")}: </span>
          {acceptance}
        </p>
      )}
      {dependsOn && dependsOn.length > 0 && (
        <p className="mt-1 text-xs text-muted-foreground">
          {t("roadmap.dependsOn")} {dependsOn.map((d) => `#${d + 1}`).join(", ")}
        </p>
      )}
    </li>
  );
}

function DraftSprintCard({
  sprint,
  index,
  totalDays,
}: {
  sprint: RoadmapDraftSprint;
  index: number;
  totalDays: number;
}) {
  const startDay = index * 7 + 1;
  const endDay = Math.min(startDay + 6, totalDays);
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">
          {t("roadmap.week")} {index + 1}
          <span className="ml-2 text-sm font-normal text-muted-foreground">
            {t("roadmap.days")} {startDay}–{endDay}
          </span>
        </CardTitle>
        <CardDescription>{sprint.title}</CardDescription>
        {sprint.description && (
          <p className="text-sm text-muted-foreground">{sprint.description}</p>
        )}
      </CardHeader>
      <CardContent>
        <ul className="space-y-2">
          {sprint.tasks.map((task: RoadmapDraftTask, i: number) => (
            <TaskRow
              key={i}
              day={task.day}
              title={task.title}
              description={task.description}
              minutes={task.estimated_minutes}
              acceptance={task.acceptance_criteria}
              dependsOn={task.depends_on}
            />
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

export function ApprovedSprintCard({ sprint }: { sprint: SprintRead }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">
          {t("roadmap.week")} {sprint.order}
          <span className="ml-2 text-sm font-normal text-muted-foreground">
            {t("roadmap.days")} {sprint.start_day}–{sprint.end_day}
          </span>
        </CardTitle>
        <CardDescription>{sprint.title}</CardDescription>
        {sprint.description && (
          <p className="text-sm text-muted-foreground">{sprint.description}</p>
        )}
      </CardHeader>
      <CardContent>
        <ul className="space-y-2">
          {sprint.tasks.map((task: RoadmapTaskRead) => (
            <TaskRow
              key={task.id}
              day={task.day}
              title={task.title}
              description={task.description}
              minutes={task.estimated_minutes}
              acceptance={task.acceptance_criteria}
              dependsOn={task.depends_on as number[] | undefined}
            />
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

export function GeneratingCard() {
  return (
    <Card aria-busy="true">
      <CardContent className="flex flex-col items-center gap-3 py-10 text-center">
        <Sparkles className="h-8 w-8 animate-pulse text-primary" aria-hidden />
        <div className="space-y-1">
          <h2 className="text-lg font-semibold">{t("roadmap.generating")}</h2>
          <p className="max-w-md text-sm text-muted-foreground">
            {t("roadmap.generatingHint")}
          </p>
        </div>
        <div className="w-full max-w-md space-y-2 pt-2">
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-4/5" />
          <Skeleton className="h-4 w-3/5" />
        </div>
      </CardContent>
    </Card>
  );
}

export function RoadmapContent({ roadmap }: { roadmap: Roadmap }) {
  const approve = useApproveRoadmap();
  const generate = useGenerateRoadmap();
  const discard = useDiscardRoadmap();

  // This component's own mutation instance drives the draft-card
  // Regenerate button — RoadmapSection's instance never sees it pending.
  if (generate.isPending) {
    return <GeneratingCard />;
  }

  if (roadmap.status === "APPROVED") {
    return (
      <div className="space-y-4">
        {roadmap.sprints.map((sprint) => (
          <ApprovedSprintCard key={sprint.id} sprint={sprint} />
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>{t("roadmap.reviewTitle")}</CardTitle>
          <CardDescription>{t("roadmap.reviewHint")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {roadmap.draft.title && (
            <div>
              <h3 className="text-lg font-semibold">{roadmap.draft.title}</h3>
              {roadmap.draft.summary && (
                <p className="mt-1 text-sm text-muted-foreground">
                  {roadmap.draft.summary}
                </p>
              )}
            </div>
          )}
          {approve.isError && (
            <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {roadmapErrorMessage(approve.error)}
            </p>
          )}
          {generate.isError && (
            <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {roadmapErrorMessage(generate.error)}
            </p>
          )}
          {discard.isError && (
            <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {roadmapErrorMessage(discard.error)}
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <Button
              onClick={() => approve.mutate(roadmap.id)}
              disabled={
                approve.isPending || generate.isPending || discard.isPending
              }
            >
              {approve.isPending ? t("roadmap.approving") : t("roadmap.approve")}
            </Button>
            <Button
              variant="outline"
              onClick={() => generate.mutate()}
              disabled={
                approve.isPending || generate.isPending || discard.isPending
              }
            >
              {t("roadmap.regenerate")}
            </Button>
            <Button
              variant="outline"
              onClick={() => discard.mutate(roadmap.id)}
              disabled={
                approve.isPending || generate.isPending || discard.isPending
              }
            >
              {discard.isPending ? t("roadmap.discarding") : t("roadmap.discard")}
            </Button>
          </div>
          {roadmap.ai_model && (
            <p className="text-xs text-muted-foreground">
              {t("roadmap.aiModel")}: {roadmap.ai_model}
            </p>
          )}
        </CardContent>
      </Card>
      {roadmap.draft.sprints.map((sprint, i) => (
        <DraftSprintCard
          key={i}
          sprint={sprint}
          index={i}
          totalDays={roadmap.target_duration_days}
        />
      ))}
    </div>
  );
}


