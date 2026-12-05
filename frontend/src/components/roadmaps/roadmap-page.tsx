"use client";

import { Pencil, Route, Sparkles, Target } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { EmptyState } from "@/components/feedback";
import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { ROUTES } from "@/lib/constants";
import { ApiError } from "@/lib/api";
import { t } from "@/lib/i18n/messages/en";
import { formatDurationDays } from "@/lib/utils";
import { useMyGoal } from "@/features/goals/hooks";
import type { Goal } from "@/features/goals/api";
import {
  useApprovedRoadmap,
  useCreateManualRoadmap,
  useDiscardRoadmap,
  useGenerateRoadmap,
  useMyRoadmap,
  useReviseRoadmap,
} from "@/features/roadmaps/hooks";
import {
  ApprovedSprintCard,
  GeneratingCard,
  RoadmapContent,
  roadmapErrorMessage,
} from "@/components/roadmaps/roadmap-section";

const LEVEL_LABEL_KEYS: Record<Goal["current_level"], string> = {
  BEGINNER: "onboarding.levelBeginner",
  INTERMEDIATE: "onboarding.levelIntermediate",
  ADVANCED: "onboarding.levelAdvanced",
};

function RoadmapPageSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true" aria-label={t("common.loading")}>
      <div className="space-y-2">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="h-4 w-72 max-w-full" />
      </div>
      <Card>
        <CardHeader>
          <Skeleton className="h-6 w-48" />
          <Skeleton className="h-4 w-40" />
        </CardHeader>
      </Card>
      {[0, 1].map((i) => (
        <Card key={i}>
          <CardHeader>
            <Skeleton className="h-5 w-40" />
            <Skeleton className="h-4 w-64 max-w-full" />
          </CardHeader>
          <CardContent className="space-y-2">
            <Skeleton className="h-4 w-full" />
            <Skeleton className="h-4 w-5/6" />
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function EmptyCard({
  title,
  body,
  ctaHref,
  ctaLabel,
}: {
  title: string;
  body: string;
  ctaHref: string;
  ctaLabel: string;
}) {
  return (
    <EmptyState
      title={title}
      body={body}
      icon={Route}
      action={
        <Button asChild>
          <Link href={ctaHref}>{ctaLabel}</Link>
        </Button>
      }
    />
  );
}

function ManualEditDialog({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const router = useRouter();
  const draftQuery = useMyRoadmap();
  const createManual = useCreateManualRoadmap();
  const discard = useDiscardRoadmap();
  const [conflict, setConflict] = useState(false);
  const [error, setError] = useState(false);

  const draftId = draftQuery.data?.status === "DRAFT" ? draftQuery.data.id : null;
  const busy = createManual.isPending || discard.isPending;

  const goToBuilder = () => {
    onOpenChange(false);
    router.push(`${ROUTES.roadmap}/new`);
  };

  const startFromScratch = () => {
    setError(false);
    createManual.mutate(undefined, {
      onSuccess: goToBuilder,
      onError: (err) => {
        if (err instanceof ApiError && err.code === "roadmap_draft_exists") {
          setConflict(true);
        } else {
          setError(true);
        }
      },
    });
  };

  const discardAndRestart = () => {
    if (!draftId) return;
    discard.mutate(draftId, {
      onSuccess: () =>
        createManual.mutate(undefined, {
          onSuccess: goToBuilder,
          onError: () => {
            setConflict(false);
            setError(true);
          },
        }),
      onError: () => setError(true),
    });
  };

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) {
          setConflict(false);
          setError(false);
        }
        onOpenChange(next);
      }}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Pencil className="h-4 w-4" aria-hidden />
            {t("roadmapPage.manualEditTitle")}
          </DialogTitle>
          <DialogDescription>
            {conflict
              ? t("roadmapPage.manualEditConflictBody")
              : t("roadmapPage.manualEditSubtitle")}
          </DialogDescription>
        </DialogHeader>

        {conflict ? (
          <>
            <p className="text-sm font-medium">
              {t("roadmapPage.manualEditConflictTitle")}
            </p>
            {discard.isError && (
              <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {roadmapErrorMessage(discard.error)}
              </p>
            )}
            <DialogFooter>
              <Button
                variant="outline"
                disabled={busy}
                onClick={discardAndRestart}
              >
                {discard.isPending
                  ? t("roadmap.discarding")
                  : t("roadmapPage.manualEditDiscardRestart")}
              </Button>
              <Button disabled={busy} onClick={goToBuilder}>
                {t("roadmapPage.manualEditResume")}
              </Button>
            </DialogFooter>
          </>
        ) : (
          <div className="space-y-3">
            <button
              type="button"
              onClick={startFromScratch}
              disabled={busy}
              className="w-full rounded-lg border border-border bg-card p-4 text-left transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-50"
            >
              <span className="block text-sm font-semibold">
                {t("roadmapPage.manualEditScratch")}
              </span>
              <span className="mt-1 block text-sm text-muted-foreground">
                {t("roadmapPage.manualEditScratchHint")}
              </span>
            </button>
            <div className="w-full rounded-lg border border-dashed border-border p-4">
              <span className="flex items-center justify-between gap-2 text-sm font-semibold">
                {t("roadmapPage.manualEditExisting")}
                <span className="rounded-full bg-muted px-2 py-0.5 text-xs font-medium text-muted-foreground">
                  {t("roadmapPage.manualEditExistingSoon")}
                </span>
              </span>
              <span className="mt-1 block text-sm text-muted-foreground">
                {t("roadmapPage.manualEditExistingHint")}
              </span>
            </div>
            {error && (
              <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {t("roadmapPage.manualEditError")}
              </p>
            )}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

function AiEditDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const [feedback, setFeedback] = useState("");
  const revise = useReviseRoadmap();

  if (revise.isPending) {
    return (
      <Dialog open={open} onOpenChange={onOpenChange}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-primary" aria-hidden />
              {t("roadmapPage.aiEditTitle")}
            </DialogTitle>
          </DialogHeader>
          <GeneratingCard />
        </DialogContent>
      </Dialog>
    );
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-primary" aria-hidden />
            {t("roadmapPage.aiEditTitle")}
          </DialogTitle>
          <DialogDescription>{t("roadmapPage.improveAiHint")}</DialogDescription>
        </DialogHeader>
        <div className="space-y-1">
          <Label htmlFor="roadmap-feedback">
            {t("roadmapPage.feedbackLabel")}
          </Label>
          <Textarea
            id="roadmap-feedback"
            rows={4}
            value={feedback}
            onChange={(e) => setFeedback(e.target.value)}
            placeholder={t("roadmapPage.feedbackPlaceholder")}
          />
        </div>
        {revise.isError && (
          <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
            {roadmapErrorMessage(revise.error)}
          </p>
        )}
        <DialogFooter>
          <Button
            disabled={feedback.trim().length < 3 || revise.isPending}
            onClick={() =>
              revise.mutate(
                { feedback: feedback.trim() },
                {
                  onSuccess: () => {
                    setFeedback("");
                    onOpenChange(false);
                  },
                },
              )
            }
          >
            {t("roadmapPage.generateRevision")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function EmptyRoadmapCard() {
  const router = useRouter();
  const generate = useGenerateRoadmap();
  const createManual = useCreateManualRoadmap();

  if (generate.isPending) return <GeneratingCard />;

  const startManual = () =>
    createManual.mutate(undefined, {
      onSuccess: () => router.push(`${ROUTES.roadmap}/new`),
    });

  return (
    <EmptyState
      title={t("roadmapPage.emptyTitle")}
      body={t("roadmapPage.emptyBody")}
      icon={Route}
      action={
        <div className="flex flex-col items-center gap-3">
          {generate.isError && (
            <p className="max-w-md rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {roadmapErrorMessage(generate.error)}
            </p>
          )}
          {createManual.isError && (
            <p className="max-w-md rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {t("roadmapPage.manualEditError")}
            </p>
          )}
          <div className="flex flex-wrap items-center justify-center gap-2">
            <Button onClick={() => generate.mutate()} disabled={createManual.isPending}>
              <Sparkles className="mr-2 h-4 w-4" aria-hidden />
              {t("roadmap.generate")}
            </Button>
            <Button
              variant="outline"
              onClick={startManual}
              disabled={generate.isPending || createManual.isPending}
            >
              <Pencil className="mr-2 h-4 w-4" aria-hidden />
              {createManual.isPending
                ? t("common.loading")
                : t("roadmapPage.manualEditScratch")}
            </Button>
          </div>
        </div>
      }
    />
  );
}

export function RoadmapPage() {
  const goalQuery = useMyGoal();
  const roadmapQuery = useApprovedRoadmap();
  const currentQuery = useMyRoadmap();
  const [manualEditOpen, setManualEditOpen] = useState(false);
  const [aiEditOpen, setAiEditOpen] = useState(false);

  const goal = goalQuery.data ?? null;
  const roadmap = roadmapQuery.data ?? null;
  const draftPending = currentQuery.data?.status === "DRAFT";

  const isLoading =
    goalQuery.isLoading || roadmapQuery.isLoading || currentQuery.isLoading;
  const isError = goalQuery.isError || roadmapQuery.isError;

  if (isLoading) return <RoadmapPageSkeleton />;

  if (isError) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>{t("roadmapPage.loadError")}</CardTitle>
        </CardHeader>
        <CardContent>
          <Button
            variant="outline"
            onClick={() => {
              goalQuery.refetch();
              roadmapQuery.refetch();
              currentQuery.refetch();
            }}
            disabled={
              goalQuery.isFetching ||
              roadmapQuery.isFetching ||
              currentQuery.isFetching
            }
          >
            {goalQuery.isFetching ||
            roadmapQuery.isFetching ||
            currentQuery.isFetching
              ? t("common.loading")
              : t("common.retry")}
          </Button>
        </CardContent>
      </Card>
    );
  }

  if (!goal) {
    return (
      <div className="space-y-6">
        <PageHeader title={t("roadmapPage.title")} description={t("roadmapPage.subtitle")} />
        <EmptyCard
          title={t("roadmapPage.emptyNoGoalTitle")}
          body={t("roadmapPage.emptyNoGoalBody")}
          ctaHref={ROUTES.onboarding}
          ctaLabel={t("roadmapPage.createGoal")}
        />
      </div>
    );
  }

  const headerActions = (
    <>
      {roadmap ? (
        <Badge variant="success">{t("roadmap.approvedBadge")}</Badge>
      ) : draftPending ? (
        <Badge variant="warning">{t("roadmapPage.statusDraft")}</Badge>
      ) : null}
      {roadmap && (
        <>
          <Button variant="outline" onClick={() => setManualEditOpen(true)}>
            <Pencil aria-hidden />
            {t("roadmapPage.editManual")}
          </Button>
          <Button variant="outline" onClick={() => setAiEditOpen(true)}>
            <Sparkles aria-hidden />
            {t("roadmapPage.editWithAi")}
          </Button>
        </>
      )}
    </>
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("roadmapPage.title")}
        description={t("roadmapPage.subtitle")}
        actions={headerActions}
      />

      {roadmap && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Target className="h-4 w-4 text-muted-foreground" aria-hidden />
              {goal.title}
            </CardTitle>
            <CardDescription>{t("roadmapPage.summaryTitle")}</CardDescription>
          </CardHeader>
          <CardContent>
            <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-3">
              <div>
                <dt className="text-xs text-muted-foreground">
                  {t("goalPage.fields.duration")}
                </dt>
                <dd className="font-medium">
                  {formatDurationDays(goal.target_duration_days)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">
                  {t("goalPage.fields.level")}
                </dt>
                <dd className="font-medium">{t(LEVEL_LABEL_KEYS[goal.current_level])}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">
                  {t("goalPage.fields.minutes")}
                </dt>
                <dd className="font-medium">
                  {goal.daily_availability_minutes} {t("goalPage.minutesValue")}
                </dd>
              </div>
            </dl>
          </CardContent>
        </Card>
      )}

      {draftPending && currentQuery.data?.status === "DRAFT" && (
        <RoadmapContent roadmap={currentQuery.data} />
      )}

      {!draftPending && !roadmap && <EmptyRoadmapCard />}

      {roadmap && draftPending && (
        <h2 className="pt-2 text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          {t("roadmapPage.currentApproved")}
        </h2>
      )}

      {roadmap &&
        roadmap.sprints.map((sprint) => (
          <ApprovedSprintCard key={sprint.id} sprint={sprint} />
        ))}

      {roadmap && <ManualEditDialog open={manualEditOpen} onOpenChange={setManualEditOpen} />}
      {roadmap && <AiEditDialog open={aiEditOpen} onOpenChange={setAiEditOpen} />}
    </div>
  );
}
