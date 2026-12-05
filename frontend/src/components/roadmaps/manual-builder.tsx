"use client";

import {
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  Pencil,
  Plus,
  Route,
  Target,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";

import { EmptyState, ErrorState } from "@/components/feedback";
import {
  DIFFICULTY_LEVELS,
  IMPORTANCE_LEVELS,
  difficultyLabel,
  importanceLabel,
  type TaskDifficulty,
  type TaskImportance,
} from "@/components/board/task-attributes";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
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
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { ROUTES } from "@/lib/constants";
import { t } from "@/lib/i18n/messages/en";
import { formatDurationDays } from "@/lib/utils";
import { useMyGoal } from "@/features/goals/hooks";
import type { Goal } from "@/features/goals/api";
import type {
  ManualDraftRequest,
  RoadmapDraftSprint,
  RoadmapDraftTask,
} from "@/features/roadmaps/api";
import {
  useApproveRoadmap,
  useDiscardRoadmap,
  useMyRoadmap,
  useUpdateManualRoadmapDraft,
} from "@/features/roadmaps/hooks";

const DAYS_PER_SPRINT = 7;
const MIN_TASK_MINUTES = 5;
const MAX_TASK_MINUTES = 240;
const DEFAULT_TASK_MINUTES = 30;

const LEVEL_LABEL_KEYS: Record<Goal["current_level"], string> = {
  BEGINNER: "onboarding.levelBeginner",
  INTERMEDIATE: "onboarding.levelIntermediate",
  ADVANCED: "onboarding.levelAdvanced",
};

interface BuilderTask {
  key: string;
  title: string;
  description: string;
  day: number;
  estimated_minutes: number;
  importance: TaskImportance;
  difficulty: TaskDifficulty;
  acceptance_criteria: string;
}

interface BuilderSprint {
  key: string;
  tasks: BuilderTask[];
}

interface BuilderDraft {
  title: string;
  summary: string;
  sprints: BuilderSprint[];
}

let keyCounter = 0;
function nextKey(prefix: string) {
  keyCounter += 1;
  return `${prefix}-${keyCounter}`;
}

function sprintDayRange(index: number, durationDays: number) {
  const start = index * DAYS_PER_SPRINT + 1;
  const end = Math.min(start + DAYS_PER_SPRINT - 1, durationDays);
  return { start, end, days: end - start + 1 };
}

function toBuilderDraft(draft: {
  title?: string;
  summary?: string;
  sprints?: RoadmapDraftSprint[];
}): BuilderDraft {
  return {
    title: draft.title ?? "",
    summary: draft.summary ?? "",
    sprints: (draft.sprints ?? []).map((s) => ({
      key: nextKey("sprint"),
      tasks: (s.tasks ?? []).map((task: RoadmapDraftTask) => ({
        key: nextKey("task"),
        title: task.title ?? "",
        description: task.description ?? "",
        day: task.day ?? 1,
        estimated_minutes: task.estimated_minutes ?? DEFAULT_TASK_MINUTES,
        importance:
          (IMPORTANCE_LEVELS as readonly string[]).includes(
            task.importance ?? "",
          )
            ? (task.importance as TaskImportance)
            : "NORMAL",
        difficulty:
          (DIFFICULTY_LEVELS as readonly string[]).includes(
            task.difficulty ?? "",
          )
            ? (task.difficulty as TaskDifficulty)
            : "MEDIUM",
        acceptance_criteria: task.acceptance_criteria ?? "",
      })),
    })),
  };
}

function toApiDraft(draft: BuilderDraft): ManualDraftRequest {
  return {
    title: draft.title.trim(),
    summary: draft.summary.trim(),
    sprints: draft.sprints.map((sprint, i) => ({
      // Sprint labels derive from order — learners never edit them.
      title: `${t("manualBuilder.sprintWeek")} ${i + 1}`,
      description: "",
      tasks: sprint.tasks.map((task) => ({
        title: task.title.trim(),
        description: task.description.trim(),
        day: task.day,
        estimated_minutes: task.estimated_minutes,
        importance: task.importance,
        difficulty: task.difficulty,
        acceptance_criteria: task.acceptance_criteria.trim(),
        depends_on: [],
      })),
    })),
  };
}

const selectClass =
  "flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground shadow-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-ring disabled:cursor-not-allowed disabled:opacity-50";

const SAVE_DEBOUNCE_MS = 800;

function TaskForm({
  initial,
  sprintIndex,
  sprintCount,
  durationDays,
  onSave,
  onCancel,
}: {
  initial: BuilderTask;
  sprintIndex: number;
  sprintCount: number;
  durationDays: number;
  onSave: (values: BuilderTask & { sprintIndex: number }) => void;
  onCancel: () => void;
}) {
  const [values, setValues] = useState({ ...initial, sprintIndex });
  const [error, setError] = useState<string | null>(null);

  const targetRange = sprintDayRange(values.sprintIndex, durationDays);
  const dayOptions = Array.from(
    { length: targetRange.days },
    (_, i) => targetRange.start + i,
  );
  // Keep the chosen day inside the target sprint's window.
  const day = Math.min(Math.max(values.day, targetRange.start), targetRange.end);

  const set = <K extends keyof typeof values>(key: K, value: (typeof values)[K]) =>
    setValues((v) => ({ ...v, [key]: value }));

  const submit = () => {
    if (!values.title.trim()) return setError(t("manualBuilder.validation.titleRequired"));
    if (!values.acceptance_criteria.trim())
      return setError(t("manualBuilder.validation.acceptanceRequired"));
    if (
      !Number.isInteger(values.estimated_minutes) ||
      values.estimated_minutes < MIN_TASK_MINUTES ||
      values.estimated_minutes > MAX_TASK_MINUTES
    )
      return setError(t("manualBuilder.validation.minutesRange"));
    onSave(values);
  };

  return (
    <div className="space-y-3 rounded-md border border-primary/40 bg-muted/40 p-3">
      <div className="space-y-1">
        <Label htmlFor={`task-title-${initial.key}`}>
          {t("manualBuilder.taskTitlePlaceholder")}
        </Label>
        <Input
          id={`task-title-${initial.key}`}
          value={values.title}
          onChange={(e) => set("title", e.target.value)}
          placeholder={t("manualBuilder.taskTitlePlaceholder")}
          autoFocus
        />
      </div>
      <div className="space-y-1">
        <Label htmlFor={`task-desc-${initial.key}`}>
          {t("manualBuilder.taskDescPlaceholder")}
        </Label>
        <Input
          id={`task-desc-${initial.key}`}
          value={values.description}
          onChange={(e) => set("description", e.target.value)}
          placeholder={t("manualBuilder.taskDescPlaceholder")}
        />
      </div>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="space-y-1">
          <Label htmlFor={`task-day-${initial.key}`}>{t("manualBuilder.taskDay")}</Label>
          <select
            id={`task-day-${initial.key}`}
            className={selectClass}
            value={day}
            onChange={(e) => set("day", Number(e.target.value))}
          >
            {dayOptions.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-1">
          <Label htmlFor={`task-min-${initial.key}`}>{t("manualBuilder.taskMinutes")}</Label>
          <Input
            id={`task-min-${initial.key}`}
            type="number"
            min={MIN_TASK_MINUTES}
            max={MAX_TASK_MINUTES}
            step={5}
            value={values.estimated_minutes}
            onChange={(e) => set("estimated_minutes", Number(e.target.value))}
          />
        </div>
        <div className="space-y-1">
          <Label htmlFor={`task-importance-${initial.key}`}>
            {t("board.importance")}
          </Label>
          <select
            id={`task-importance-${initial.key}`}
            className={selectClass}
            value={values.importance}
            onChange={(e) => set("importance", e.target.value as TaskImportance)}
          >
            {IMPORTANCE_LEVELS.map((level) => (
              <option key={level} value={level}>
                {importanceLabel(level)}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-1">
          <Label htmlFor={`task-difficulty-${initial.key}`}>
            {t("board.difficulty")}
          </Label>
          <select
            id={`task-difficulty-${initial.key}`}
            className={selectClass}
            value={values.difficulty}
            onChange={(e) => set("difficulty", e.target.value as TaskDifficulty)}
          >
            {DIFFICULTY_LEVELS.map((level) => (
              <option key={level} value={level}>
                {difficultyLabel(level)}
              </option>
            ))}
          </select>
        </div>
        {sprintCount > 1 && (
          <div className="col-span-2 space-y-1">
            <Label htmlFor={`task-sprint-${initial.key}`}>
              {t("manualBuilder.moveToSprint")}
            </Label>
            <select
              id={`task-sprint-${initial.key}`}
              className={selectClass}
              value={values.sprintIndex}
              onChange={(e) => set("sprintIndex", Number(e.target.value))}
            >
              {Array.from({ length: sprintCount }).map((_, i) => (
                <option key={i} value={i}>
                  {t("manualBuilder.sprintWeek")} {i + 1}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>
      <div className="space-y-1">
        <Label htmlFor={`task-acc-${initial.key}`}>
          {t("manualBuilder.taskAcceptance")}
        </Label>
        <Input
          id={`task-acc-${initial.key}`}
          value={values.acceptance_criteria}
          onChange={(e) => set("acceptance_criteria", e.target.value)}
          placeholder={t("manualBuilder.taskAcceptancePlaceholder")}
        />
      </div>
      {error && <p className="text-sm text-destructive">{error}</p>}
      <div className="flex flex-wrap gap-2 pt-1">
        <Button size="sm" onClick={submit}>
          {t("manualBuilder.saveTask")}
        </Button>
        <Button size="sm" variant="ghost" onClick={onCancel}>
          {t("manualBuilder.cancelTask")}
        </Button>
      </div>
    </div>
  );
}

export function ManualRoadmapBuilder() {
  const router = useRouter();
  const goalQuery = useMyGoal();
  const roadmapQuery = useMyRoadmap();
  const updateDraft = useUpdateManualRoadmapDraft();
  const approve = useApproveRoadmap();
  const discard = useDiscardRoadmap();

  const [draft, setDraft] = useState<BuilderDraft | null>(null);
  const [loadedFor, setLoadedFor] = useState<string | null>(null);
  const [editingKey, setEditingKey] = useState<string | null>(null);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [discardOpen, setDiscardOpen] = useState(false);
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const roadmap = roadmapQuery.data ?? null;
  const goal = goalQuery.data ?? null;
  const durationDays = roadmap?.target_duration_days ?? goal?.target_duration_days ?? 0;

  // Load the draft once per roadmap id (render-phase state adjustment —
  // the documented alternative to setState-in-effect).
  if (roadmap?.status === "DRAFT" && loadedFor !== roadmap.id) {
    setDraft(toBuilderDraft(roadmap.draft));
    setLoadedFor(roadmap.id);
  }

  const persist = (next: BuilderDraft) => {
    setDraft(next);
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => {
      updateDraft.mutate(toApiDraft(next));
    }, SAVE_DEBOUNCE_MS);
  };

  const patchDraft = (patch: Partial<BuilderDraft>) => {
    if (!draft) return;
    persist({ ...draft, ...patch });
  };

  const defaultTaskMinutes = goal?.default_task_minutes ?? DEFAULT_TASK_MINUTES;
  const defaultTaskDifficulty =
    goal?.default_task_difficulty ?? "MEDIUM";

  const addTask = (sprintIndex: number) => {
    if (!draft) return;
    const range = sprintDayRange(sprintIndex, durationDays);
    const task: BuilderTask = {
      key: nextKey("task"),
      title: "",
      description: "",
      day: range.start,
      estimated_minutes: defaultTaskMinutes,
      importance: "NORMAL",
      difficulty: (DIFFICULTY_LEVELS as readonly string[]).includes(
        defaultTaskDifficulty,
      )
        ? (defaultTaskDifficulty as TaskDifficulty)
        : "MEDIUM",
      acceptance_criteria: "",
    };
    const sprints = draft.sprints.map((s, i) =>
      i === sprintIndex ? { ...s, tasks: [...s.tasks, task] } : s,
    );
    persist({ ...draft, sprints });
    setEditingKey(task.key);
  };

  const saveTask = (values: BuilderTask & { sprintIndex: number }) => {
    if (!draft) return;
    const cleaned: BuilderTask = {
      key: values.key,
      title: values.title.trim(),
      description: values.description.trim(),
      day: values.day,
      estimated_minutes: values.estimated_minutes,
      importance: values.importance,
      difficulty: values.difficulty,
      acceptance_criteria: values.acceptance_criteria.trim(),
    };
    const target = values.sprintIndex;
    const range = sprintDayRange(target, durationDays);
    // Clamp the day into the target sprint's window.
    cleaned.day = Math.min(Math.max(cleaned.day, range.start), range.end);

    const sprints = draft.sprints.map((s) => ({
      ...s,
      tasks: s.tasks.filter((task) => task.key !== values.key),
    }));
    sprints[target] = {
      ...sprints[target],
      tasks: [...sprints[target].tasks, cleaned],
    };
    persist({ ...draft, sprints });
    setEditingKey(null);
  };

  const deleteTask = (sprintIndex: number, taskKey: string) => {
    if (!draft) return;
    const sprints = draft.sprints.map((s, i) =>
      i === sprintIndex
        ? { ...s, tasks: s.tasks.filter((task) => task.key !== taskKey) }
        : s,
    );
    persist({ ...draft, sprints });
    if (editingKey === taskKey) setEditingKey(null);
  };

  const moveTask = (sprintIndex: number, taskKey: string, dir: -1 | 1) => {
    if (!draft) return;
    const sprints = draft.sprints.map((s) => ({ ...s, tasks: [...s.tasks] }));
    const tasks = sprints[sprintIndex].tasks;
    const idx = tasks.findIndex((task) => task.key === taskKey);
    const next = idx + dir;
    if (idx < 0 || next < 0 || next >= tasks.length) return;
    [tasks[idx], tasks[next]] = [tasks[next], tasks[idx]];
    persist({ ...draft, sprints });
  };

  const totalTasks = draft?.sprints.reduce((n, s) => n + s.tasks.length, 0) ?? 0;
  const totalMinutes =
    draft?.sprints.reduce(
      (n, s) => n + s.tasks.reduce((m, task) => m + task.estimated_minutes, 0),
      0,
    ) ?? 0;

  const warnings: string[] = [];
  if (draft) {
    if (totalTasks === 0) {
      warnings.push(t("manualBuilder.warningNoTasks"));
    }
    draft.sprints.forEach((sprint, i) => {
      const label = `${t("manualBuilder.sprintWeek")} ${i + 1}`;
      if (sprint.tasks.some((task) => !task.title.trim() || !task.acceptance_criteria.trim()))
        warnings.push(`${label} ${t("manualBuilder.warningTaskFields")}.`);
    });
  }

  if (goalQuery.isLoading || roadmapQuery.isLoading) {
    return (
      <div className="space-y-6" aria-busy="true" aria-label={t("common.loading")}>
        <div className="space-y-2">
          <Skeleton className="h-8 w-56" />
          <Skeleton className="h-4 w-80 max-w-full" />
        </div>
        <Card>
          <CardContent className="space-y-3 py-6">
            <Skeleton className="h-5 w-40" />
            <Skeleton className="h-4 w-64 max-w-full" />
          </CardContent>
        </Card>
        {[0, 1].map((i) => (
          <Card key={i}>
            <CardHeader>
              <Skeleton className="h-5 w-40" />
              <Skeleton className="h-4 w-56 max-w-full" />
            </CardHeader>
            <CardContent className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </CardContent>
          </Card>
        ))}
      </div>
    );
  }

  if (goalQuery.isError || roadmapQuery.isError) {
    return (
      <ErrorState
        message={t("manualBuilder.loadError")}
        onRetry={() => {
          goalQuery.refetch();
          roadmapQuery.refetch();
        }}
        retrying={goalQuery.isFetching || roadmapQuery.isFetching}
      />
    );
  }

  if (!goal || !roadmap || roadmap.status !== "DRAFT" || !draft) {
    return (
      <EmptyState
        title={t("manualBuilder.emptyTitle")}
        body={t("manualBuilder.emptyBody")}
        icon={Route}
        action={
          <Button asChild>
            <Link href={ROUTES.roadmap}>{t("manualBuilder.backToRoadmap")}</Link>
          </Button>
        }
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Button variant="ghost" size="sm" asChild className="-ml-3 mb-1">
            <Link href={ROUTES.roadmap}>← {t("manualBuilder.backToRoadmap")}</Link>
          </Button>
          <h1 className="text-2xl font-semibold tracking-tight">
            {t("manualBuilder.title")}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {t("manualBuilder.subtitle")}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-muted-foreground" role="status">
            {updateDraft.isPending
              ? t("manualBuilder.saving")
              : updateDraft.isError
                ? t("manualBuilder.saveFailed")
                : updateDraft.isSuccess
                  ? t("manualBuilder.saved")
                  : ""}
          </span>
          {updateDraft.isError && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => updateDraft.mutate(toApiDraft(draft))}
            >
              {t("manualBuilder.retrySave")}
            </Button>
          )}
          <Button variant="ghost" size="sm" onClick={() => setDiscardOpen(true)}>
            <Trash2 aria-hidden />
            {t("roadmap.discard")}
          </Button>
          <Button size="sm" onClick={() => setPreviewOpen(true)}>
            <CheckCircle2 aria-hidden />
            {t("manualBuilder.previewTitle")}
          </Button>
        </div>
      </div>

      {/* Goal context */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Target className="h-4 w-4 text-muted-foreground" aria-hidden />
            {t("manualBuilder.goalContext")}: {goal.title}
          </CardTitle>
        </CardHeader>
        <CardContent>
          <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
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
            <div>
              <dt className="text-xs text-muted-foreground">
                {t("manualBuilder.stats.sprints")}
              </dt>
              <dd className="font-medium">
                {draft.sprints.length} · {totalTasks} {t("manualBuilder.stats.tasks")} ·{" "}
                {totalMinutes} {t("manualBuilder.stats.minutes")}
              </dd>
            </div>
          </dl>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <Label htmlFor="builder-title">
                {t("manualBuilder.roadmapTitleLabel")}
              </Label>
              <Input
                id="builder-title"
                value={draft.title}
                onChange={(e) => patchDraft({ title: e.target.value })}
                placeholder={t("manualBuilder.roadmapTitlePlaceholder")}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="builder-summary">
                {t("manualBuilder.roadmapSummaryLabel")}
              </Label>
              <Input
                id="builder-summary"
                value={draft.summary}
                onChange={(e) => patchDraft({ summary: e.target.value })}
                placeholder={t("manualBuilder.roadmapSummaryPlaceholder")}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Sprints */}
      {draft.sprints.map((sprint, sprintIndex) => {
        const range = sprintDayRange(sprintIndex, durationDays);
        const sprintMinutes = sprint.tasks.reduce(
          (n, task) => n + task.estimated_minutes,
          0,
        );
        return (
          <Card key={sprint.key}>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="text-base">
                  {t("manualBuilder.sprintWeek")} {sprintIndex + 1}
                  <span className="ml-2 text-sm font-normal text-muted-foreground">
                    {t("roadmap.days")} {range.start}–{range.end}
                  </span>
                </CardTitle>
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <Badge variant="secondary">
                    {sprint.tasks.length} {t("manualBuilder.sprintTasks")}
                  </Badge>
                  <span>
                    {sprintMinutes} {t("manualBuilder.sprintMinutes")}
                  </span>
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-2">
              {sprint.tasks.length === 0 && (
                <p className="rounded-md border border-dashed border-border px-3 py-4 text-center text-sm text-muted-foreground">
                  {t("manualBuilder.noTasks")}
                </p>
              )}
              <ul className="space-y-2">
                {sprint.tasks.map((task, taskIndex) =>
                  editingKey === task.key ? (
                    <li key={task.key}>
                      <TaskForm
                        initial={task}
                        sprintIndex={sprintIndex}
                        sprintCount={draft.sprints.length}
                        durationDays={durationDays}
                        onSave={saveTask}
                        onCancel={() => setEditingKey(null)}
                      />
                    </li>
                  ) : (
                    <li
                      key={task.key}
                      className="flex items-start gap-2 rounded-md border border-border bg-card p-3"
                    >
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
                          <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                            {t("roadmap.day")} {task.day}
                          </span>
                          <span className="text-sm font-medium">
                            {task.title || "…"}
                          </span>
                          <span className="text-xs text-muted-foreground">
                            · {task.estimated_minutes} {t("roadmap.minutes")}
                          </span>
                          <Badge variant="secondary">
                            {importanceLabel(task.importance)}
                          </Badge>
                          <Badge variant="outline">
                            {difficultyLabel(task.difficulty)}
                          </Badge>
                        </div>
                        {task.description && (
                          <p className="mt-1 truncate text-sm text-muted-foreground">
                            {task.description}
                          </p>
                        )}
                      </div>
                      <div className="flex shrink-0 items-center gap-0.5">
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-8 w-8"
                          onClick={() => moveTask(sprintIndex, task.key, -1)}
                          disabled={taskIndex === 0}
                          aria-label={t("manualBuilder.moveUp")}
                        >
                          <ArrowUp aria-hidden />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-8 w-8"
                          onClick={() => moveTask(sprintIndex, task.key, 1)}
                          disabled={taskIndex === sprint.tasks.length - 1}
                          aria-label={t("manualBuilder.moveDown")}
                        >
                          <ArrowDown aria-hidden />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-8 w-8"
                          onClick={() => setEditingKey(task.key)}
                          aria-label={t("manualBuilder.editTask")}
                        >
                          <Pencil aria-hidden />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-8 w-8 text-destructive"
                          onClick={() => deleteTask(sprintIndex, task.key)}
                          aria-label={t("manualBuilder.deleteTask")}
                        >
                          <Trash2 aria-hidden />
                        </Button>
                      </div>
                    </li>
                  ),
                )}
              </ul>
              <Button
                variant="outline"
                size="sm"
                className="mt-1"
                onClick={() => addTask(sprintIndex)}
              >
                <Plus aria-hidden />
                {t("manualBuilder.addTask")}
              </Button>
            </CardContent>
          </Card>
        );
      })}

      {/* Preview & approve dialog */}
      <Dialog open={previewOpen} onOpenChange={setPreviewOpen}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>{t("manualBuilder.previewTitle")}</DialogTitle>
            <DialogDescription>{t("manualBuilder.previewHint")}</DialogDescription>
          </DialogHeader>
          <div className="max-h-[50vh] space-y-3 overflow-y-auto pr-1">
            {draft.title.trim() && (
              <p className="text-base font-semibold">{draft.title.trim()}</p>
            )}
            {draft.summary.trim() && (
              <p className="text-sm text-muted-foreground">{draft.summary.trim()}</p>
            )}
            {warnings.length > 0 && (
              <div className="rounded-md border border-warning/40 bg-warning/10 px-4 py-3">
                <p className="text-sm font-medium">{t("manualBuilder.warningsTitle")}</p>
                <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-muted-foreground">
                  {warnings.map((warning, i) => (
                    <li key={i}>{warning}</li>
                  ))}
                </ul>
              </div>
            )}
            {draft.sprints.map((sprint, i) => {
              const range = sprintDayRange(i, durationDays);
              return (
                <div key={sprint.key} className="rounded-md border border-border p-3">
                  <p className="text-sm font-semibold">
                    {t("manualBuilder.sprintWeek")} {i + 1}
                    <span className="ml-2 text-xs font-normal text-muted-foreground">
                      {t("roadmap.days")} {range.start}–{range.end} ·{" "}
                      {sprint.tasks.length} {t("manualBuilder.sprintTasks")}
                    </span>
                  </p>
                  <ul className="mt-2 space-y-1">
                    {sprint.tasks.map((task) => (
                      <li key={task.key} className="text-sm">
                        <span className="text-xs text-muted-foreground">
                          {t("roadmap.day")} {task.day} · {task.estimated_minutes}{" "}
                          {t("roadmap.minutes")} · {importanceLabel(task.importance)} ·{" "}
                          {difficultyLabel(task.difficulty)} —
                        </span>{" "}
                        {task.title}
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
          {approve.isError && (
            <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {t("manualBuilder.approveError")}
            </p>
          )}
          <DialogFooter>
            <Button variant="ghost" onClick={() => setPreviewOpen(false)}>
              {t("manualBuilder.backToEdit")}
            </Button>
            <Button
              disabled={approve.isPending || updateDraft.isPending}
              onClick={() => {
                if (!roadmap || !draft) return;
                // Flush any pending debounced save so approval sees the
                // latest draft, then approve.
                if (saveTimer.current) {
                  clearTimeout(saveTimer.current);
                  saveTimer.current = null;
                }
                updateDraft.mutate(toApiDraft(draft), {
                  onSuccess: () =>
                    approve.mutate(roadmap.id, {
                      onSuccess: () => {
                        setPreviewOpen(false);
                        router.push(ROUTES.roadmap);
                      },
                    }),
                });
              }}
            >
              {approve.isPending
                ? t("manualBuilder.approving")
                : t("manualBuilder.approve")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Discard dialog */}
      <Dialog open={discardOpen} onOpenChange={setDiscardOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t("manualBuilder.discardTitle")}</DialogTitle>
            <DialogDescription>{t("manualBuilder.discardBody")}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setDiscardOpen(false)}>
              {t("manualBuilder.cancel")}
            </Button>
            <Button
              variant="destructive"
              disabled={discard.isPending}
              onClick={() => {
                if (!roadmap) return;
                discard.mutate(roadmap.id, {
                  onSuccess: () => {
                    setDiscardOpen(false);
                    router.push(ROUTES.roadmap);
                  },
                });
              }}
            >
              {discard.isPending
                ? t("manualBuilder.discarding")
                : t("manualBuilder.discardConfirm")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
