"use client";

import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  PointerSensor,
  closestCorners,
  useDroppable,
  useSensor,
  useSensors,
  type DragEndEvent,
  type DragOverEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import {
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import {
  CheckCircle2,
  Clock,
  MoreHorizontal,
  Plus,
  Trash2,
} from "lucide-react";
import { useMemo, useRef, useState } from "react";
import Link from "next/link";

import { PageHeader } from "@/components/page-header";
import {
  DIFFICULTY_LEVELS,
  IMPORTANCE_LEVELS,
  difficultyLabel,
  importanceDotClass,
  importanceLabel,
  taskCardChromeClass,
} from "@/components/board/task-attributes";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { ROUTES } from "@/lib/constants";
import { ApiError } from "@/lib/api";
import { t } from "@/lib/i18n/messages/en";
import { cn } from "@/lib/utils";
import type {
  BoardColumn,
  BoardColumnColor,
  BoardTask,
  TaskCreateRequest,
  TaskUpdateRequest,
} from "@/features/tasks/api";
import {
  useBoardColumns,
  useBoardSprints,
  useBoardTasks,
  useCreateColumn,
  useCreateTask,
  useDeleteColumn,
  useUpdateColumn,
  useUpdateTask,
} from "@/features/tasks/hooks";
import { useMyGoal } from "@/features/goals/hooks";

/** Restrained accent per column colour token (design-token classes). */
const COLUMN_DOT: Record<string, string> = {
  slate: "bg-slate-400",
  blue: "bg-blue-500",
  green: "bg-emerald-500",
  amber: "bg-amber-500",
  red: "bg-red-500",
  violet: "bg-violet-500",
  pink: "bg-pink-500",
};

const COLUMN_SWATCH: Record<BoardColumnColor, string> = {
  slate: "bg-slate-400",
  blue: "bg-blue-500",
  green: "bg-emerald-500",
  amber: "bg-amber-500",
  red: "bg-red-500",
  violet: "bg-violet-500",
  pink: "bg-pink-500",
};

const COLUMN_COLORS = Object.keys(COLUMN_SWATCH) as BoardColumnColor[];

/** columnId -> ordered task ids (drag preview + grouping). */
type ColumnItems = Record<string, string[]>;

function sameTaskOrder(a: string[], b: string[]): boolean {
  return a.length === b.length && a.every((id, index) => id === b[index]);
}

function removeColumnItem(items: ColumnItems, id: string): ColumnItems {
  let next: ColumnItems | null = null;
  for (const key of Object.keys(items)) {
    const columnItems = items[key];
    const index = columnItems.indexOf(id);
    if (index === -1) continue;
    next ??= Object.fromEntries(
      Object.entries(items).map(([k, v]) => [k, [...v]]),
    );
    next[key] = [
      ...columnItems.slice(0, index),
      ...columnItems.slice(index + 1),
    ];
  }
  return next ?? items;
}

function moveColumnItem(
  items: ColumnItems,
  id: string,
  columnId: string,
  index: number,
): ColumnItems {
  const withoutActive = removeColumnItem(items, id);
  const targetItems = withoutActive[columnId] ?? [];
  const clampedIndex = Math.max(0, Math.min(index, targetItems.length));
  const nextTargetItems = [
    ...targetItems.slice(0, clampedIndex),
    id,
    ...targetItems.slice(clampedIndex),
  ];
  const next: ColumnItems = {
    ...withoutActive,
    [columnId]: nextTargetItems,
  };
  return Object.keys(items).every((key) =>
    sameTaskOrder(next[key] ?? [], items[key] ?? []),
  )
    ? items
    : next;
}

function findColumnForTask(
  items: ColumnItems,
  id: string,
): string | undefined {
  return Object.keys(items).find((key) => items[key].includes(id));
}

function resolveDropColumn(
  overId: string | number,
  items: ColumnItems,
): string | undefined {
  const key = String(overId);
  if (key in items) return key;
  return findColumnForTask(items, key);
}

function isMentorEdited(task: BoardTask): boolean {
  return (
    task.last_modified_by != null && task.last_modified_by !== task.owner_id
  );
}

function BoardSkeleton({ columns = 3 }: { columns?: number }) {
  return (
    <div
      className="flex gap-4 overflow-hidden"
      aria-busy="true"
      aria-label={t("common.loading")}
    >
      {Array.from({ length: columns }).map((_, col) => (
        <div key={col} className="w-72 shrink-0 space-y-3">
          <Skeleton className="h-6 w-28" />
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-28 w-full rounded-lg" />
          ))}
        </div>
      ))}
    </div>
  );
}

function TaskCardView({ task }: { task: BoardTask }) {
  return (
    <div className="space-y-2">
      <div className="flex items-start justify-between gap-2">
        <h3 className="text-sm font-medium leading-snug">{task.title}</h3>
        <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-border/70 bg-muted/60 px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
          <span
            className={cn(
              "h-1.5 w-1.5 rounded-full",
              importanceDotClass(task.importance),
            )}
            aria-hidden="true"
          />
          {importanceLabel(task.importance)}
        </span>
      </div>
      {isMentorEdited(task) && task.last_modified_by_email && (
        <p className="text-[11px] italic text-muted-foreground">
          {t("board.editedBy").replace("{email}", task.last_modified_by_email)}
        </p>
      )}
      <p className="line-clamp-2 text-xs text-muted-foreground">
        {task.description}
      </p>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
        <Badge variant="default">
          {t("board.sprint")} {task.sprint_order}
        </Badge>
        <span className="inline-flex items-center rounded-full border border-border/70 px-2 py-0.5 text-[11px] font-medium">
          {difficultyLabel(task.difficulty)}
        </span>
        <span className="inline-flex items-center gap-1">
          <Clock className="h-3 w-3" aria-hidden="true" />
          {task.estimated_minutes} {t("board.minutes")}
        </span>
        <span>
          {t("board.day")} {task.day}
        </span>
      </div>
      {task.acceptance_criteria && (
        <p className="line-clamp-2 border-t border-border pt-2 text-xs italic text-muted-foreground">
          {task.acceptance_criteria}
        </p>
      )}
    </div>
  );
}

function SortableTaskCard({
  task,
  pending,
  onOpen,
  wasRecentDrag,
}: {
  task: BoardTask;
  pending: boolean;
  onOpen: () => void;
  wasRecentDrag: () => boolean;
}) {
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id: task.id, disabled: pending });

  const onKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    // Let dnd-kit handle Space (lift/move/drop); Enter opens the detail dialog.
    (
      listeners?.onKeyDown as
        | ((e: React.KeyboardEvent<HTMLDivElement>) => void)
        | undefined
    )?.(event);
    if (event.key === "Enter") {
      event.preventDefault();
      onOpen();
    }
  };

  const onPointerDown = (event: React.PointerEvent<HTMLDivElement>) => {
    const target = event.target as HTMLElement;
    const interactiveTarget = target.closest(
      "button, a, input, textarea, select, [role='button'], [role='menuitem']",
    );
    if (interactiveTarget && interactiveTarget !== event.currentTarget) {
      event.stopPropagation();
      return;
    }
    (
      listeners?.onPointerDown as
        | ((e: React.PointerEvent<HTMLDivElement>) => void)
        | undefined
    )?.(event);
  };

  return (
    <div
      ref={setNodeRef}
      style={{
        transform: CSS.Transform.toString(transform),
        transition,
      }}
      {...attributes}
      {...listeners}
      onPointerDown={onPointerDown}
      onClick={() => {
        if (wasRecentDrag()) return;
        onOpen();
      }}
      onKeyDown={onKeyDown}
      className={cn(
        "w-full cursor-grab select-none rounded-xl border p-3.5 text-left shadow-sm",
        taskCardChromeClass(task.importance, task.difficulty),
        "transition-[border-color,box-shadow,opacity] duration-150",
        "hover:border-primary/30 hover:shadow-md",
        "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
        "active:cursor-grabbing",
        isDragging &&
          "border-dashed border-primary/60 bg-primary/10 shadow-none",
        pending && "cursor-not-allowed opacity-60",
      )}
    >
      {isDragging ? (
        <div className="relative">
          <div className="opacity-30">
            <TaskCardView task={task} />
          </div>
          <span
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 flex items-center justify-center px-3 text-center text-xs font-semibold text-primary"
          >
            {t("board.dropSlot")}
          </span>
        </div>
      ) : (
        <TaskCardView task={task} />
      )}
    </div>
  );
}

function TaskColumn({
  column,
  index,
  total,
  tasks,
  dropTarget,
  isPending,
  onOpenTask,
  wasRecentDrag,
  onEditColumn,
  onMoveColumn,
  onDeleteColumn,
  columnActionPending,
}: {
  column: BoardColumn;
  index: number;
  total: number;
  tasks: BoardTask[];
  dropTarget: boolean;
  isPending: (id: string) => boolean;
  onOpenTask: (task: BoardTask) => void;
  wasRecentDrag: () => boolean;
  onEditColumn: (column: BoardColumn) => void;
  onMoveColumn: (column: BoardColumn, direction: -1 | 1) => void;
  onDeleteColumn: (column: BoardColumn) => void;
  columnActionPending: boolean;
}) {
  const { setNodeRef } = useDroppable({ id: column.id });
  const deleteDisabledReason = column.is_done
    ? t("board.deleteColumnDisabledDone")
    : (column.task_count ?? 0) > 0
      ? t("board.deleteColumnDisabledTasks")
      : total <= 1
        ? t("board.deleteColumnDisabledLast")
        : null;

  return (
    <section
      ref={setNodeRef}
      aria-label={column.name}
      className={cn(
        "flex min-h-[140px] w-72 shrink-0 flex-col gap-2.5 rounded-xl border border-border/70 bg-muted/30 p-2.5 transition-[border-color,background-color,box-shadow] duration-200",
        dropTarget
          ? "border-primary/60 bg-primary/10 shadow-sm ring-2 ring-primary/20"
          : "",
      )}
    >
      <h2 className="flex items-center gap-2 px-1.5 pt-1 text-sm font-semibold">
        <span
          className={cn(
            "h-2 w-2 rounded-full",
            COLUMN_DOT[column.color] ?? COLUMN_DOT.slate,
          )}
          aria-hidden="true"
        />
        <span className="truncate">{column.name}</span>
        {column.is_done && (
          <CheckCircle2
            className="h-3.5 w-3.5 shrink-0 text-success"
            aria-hidden="true"
          />
        )}
        <span className="ml-auto shrink-0 rounded-full bg-muted px-2 py-0.5 text-xs font-normal text-muted-foreground">
          {tasks.length}
        </span>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button
              type="button"
              aria-label={t("board.columnMenu")}
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
            >
              <MoreHorizontal className="h-4 w-4" aria-hidden="true" />
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onClick={() => onEditColumn(column)}>
              {t("board.editColumnTitle")}
            </DropdownMenuItem>
            <DropdownMenuItem
              disabled={index === 0 || columnActionPending}
              onClick={() => onMoveColumn(column, -1)}
            >
              {t("board.moveColumnLeft")}
            </DropdownMenuItem>
            <DropdownMenuItem
              disabled={index === total - 1 || columnActionPending}
              onClick={() => onMoveColumn(column, 1)}
            >
              {t("board.moveColumnRight")}
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem
              disabled={deleteDisabledReason !== null || columnActionPending}
              title={deleteDisabledReason ?? undefined}
              className="text-destructive focus:text-destructive"
              onClick={() => onDeleteColumn(column)}
            >
              <Trash2 className="mr-2 h-4 w-4" aria-hidden="true" />
              {t("board.deleteColumn")}
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </h2>
      <SortableContext
        items={tasks.map((task) => task.id)}
        strategy={verticalListSortingStrategy}
      >
        <div className="flex flex-col gap-2.5">
          {tasks.length === 0 ? (
            <div
              className={cn(
                "flex min-h-[88px] items-center justify-center rounded-lg border border-dashed px-3 py-6 text-center text-xs",
                dropTarget
                  ? "border-primary/60 text-primary"
                  : "border-border text-muted-foreground",
              )}
            >
              {dropTarget ? t("board.dropHere") : "—"}
            </div>
          ) : (
            tasks.map((task) => (
              <SortableTaskCard
                key={task.id}
                task={task}
                pending={isPending(task.id)}
                onOpen={() => onOpenTask(task)}
                wasRecentDrag={wasRecentDrag}
              />
            ))
          )}
        </div>
      </SortableContext>
    </section>
  );
}

function ColumnFormDialog({
  column,
  pending,
  error,
  onSubmit,
  onClose,
}: {
  column: BoardColumn | null;
  pending: boolean;
  error: string | null;
  onSubmit: (data: { name: string; color: BoardColumnColor }) => void;
  onClose: () => void;
}) {
  const [name, setName] = useState(column?.name ?? "");
  const [color, setColor] = useState<BoardColumnColor>(
    column?.color ?? "slate",
  );
  const editing = column !== null;

  const submit = () => {
    const trimmed = name.trim();
    if (!trimmed) return;
    onSubmit({ name: trimmed, color });
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>
            {editing ? t("board.editColumnTitle") : t("board.addColumnTitle")}
          </DialogTitle>
          <DialogDescription className="sr-only">
            {editing ? t("board.editColumnTitle") : t("board.addColumnTitle")}
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          <div className="space-y-1">
            <Label htmlFor="col-name">{t("board.columnNameLabel")}</Label>
            <Input
              id="col-name"
              value={name}
              maxLength={60}
              placeholder={t("board.columnNamePlaceholder")}
              onChange={(e) => setName(e.target.value)}
            />
          </div>
          <div className="space-y-1">
            <Label>{t("board.columnColorLabel")}</Label>
            <div className="flex flex-wrap gap-2" role="radiogroup">
              {COLUMN_COLORS.map((c) => (
                <button
                  key={c}
                  type="button"
                  role="radio"
                  aria-checked={color === c}
                  aria-label={c}
                  onClick={() => setColor(c as BoardColumnColor)}
                  className={cn(
                    "h-9 w-9 rounded-full transition-transform",
                    COLUMN_SWATCH[c],
                    "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
                    color === c
                      ? "scale-110 ring-2 ring-foreground/40"
                      : "hover:scale-105",
                  )}
                />
              ))}
            </div>
          </div>
          {error && (
            <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {error}
            </p>
          )}
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button
            disabled={pending || name.trim().length === 0}
            onClick={submit}
          >
            {pending ? t("common.loading") : t("common.save")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function TaskDetailDialog({
  task,
  columns,
  pending,
  updateError,
  onMove,
  onEdit,
  onClose,
}: {
  task: BoardTask | null;
  columns: BoardColumn[];
  pending: boolean;
  updateError: boolean;
  onMove: (task: BoardTask, columnId: string) => void;
  onEdit: (task: BoardTask) => void;
  onClose: () => void;
}) {
  if (!task) return null;
  const otherColumns = columns.filter((c) => c.id !== task.column);
  const dependsOn = Array.isArray(task.depends_on)
    ? (task.depends_on as number[])
    : [];

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
            {t("board.sprint")} {task.sprint_order} · {task.column_name}
          </p>
          <DialogTitle className="text-lg">{task.title}</DialogTitle>
          <DialogDescription className="sr-only">
            {t("board.detailTitle")}
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
            <div>
              <dt className="text-xs text-muted-foreground">{t("board.day")}</dt>
              <dd className="font-medium">{task.day}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">
                {t("board.minutes")}
              </dt>
              <dd className="font-medium">{task.estimated_minutes}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">
                {t("board.importance")}
              </dt>
              <dd className="font-medium">
                {importanceLabel(task.importance)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">
                {t("board.difficulty")}
              </dt>
              <dd className="font-medium">
                {difficultyLabel(task.difficulty)}
              </dd>
            </div>
          </dl>

          {isMentorEdited(task) && task.last_modified_by_email && (
            <p className="rounded-md bg-muted px-3 py-2 text-xs italic text-muted-foreground">
              {t("board.editedBy").replace(
                "{email}",
                task.last_modified_by_email,
              )}
            </p>
          )}

          {task.description && (
            <section className="space-y-1">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                {t("board.descriptionLabel")}
              </h3>
              <p className="text-sm whitespace-pre-wrap">{task.description}</p>
            </section>
          )}

          {task.acceptance_criteria && (
            <section className="space-y-1">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                {t("board.acceptanceLabel")}
              </h3>
              <p className="text-sm whitespace-pre-wrap">
                {task.acceptance_criteria}
              </p>
            </section>
          )}

          {dependsOn.length > 0 && (
            <p className="text-xs text-muted-foreground">
              {t("board.dependsOn")} {dependsOn.map((d) => `#${d + 1}`).join(", ")}
            </p>
          )}

          {updateError && (
            <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {t("board.updateError")}
            </p>
          )}

          <section className="space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              {t("board.moveToColumn")}
            </h3>
            {otherColumns.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                {t("board.noMoves")}
              </p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {otherColumns.map((col) => (
                  <Button
                    key={col.id}
                    variant="outline"
                    size="sm"
                    disabled={pending}
                    onClick={() => onMove(task, col.id)}
                  >
                    <span
                      className={cn(
                        "mr-1.5 h-2 w-2 rounded-full",
                        COLUMN_DOT[col.color] ?? COLUMN_DOT.slate,
                      )}
                      aria-hidden="true"
                    />
                    {col.name}
                  </Button>
                ))}
              </div>
            )}
          </section>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => onEdit(task)}>
            {t("board.editTask")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

const selectClass =
  "flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground shadow-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-ring disabled:cursor-not-allowed disabled:opacity-50";

function TaskFormDialog({
  mode,
  task,
  open,
  columns,
  sprints,
  sprintsLoading,
  sprintsError,
  pending,
  error,
  defaultMinutes,
  defaultDifficulty,
  onCreate,
  onUpdate,
  onClose,
}: {
  mode: "create" | "edit";
  task: BoardTask | null;
  open: boolean;
  columns: BoardColumn[];
  sprints: { id: string; label: string }[];
  sprintsLoading: boolean;
  sprintsError: boolean;
  pending: boolean;
  error: boolean;
  defaultMinutes: number;
  defaultDifficulty: string;
  onCreate: (data: TaskCreateRequest) => void;
  onUpdate: (data: TaskUpdateRequest) => void;
  onClose: () => void;
}) {
  const editing = mode === "edit" && task !== null;
  const [form, setForm] = useState({
    column: task?.column ?? columns[0]?.id ?? "",
    sprint: "",
    title: task?.title ?? "",
    day: task?.day ?? 1,
    estimated_minutes: task?.estimated_minutes ?? defaultMinutes,
    description: task?.description ?? "",
    acceptance_criteria: task?.acceptance_criteria ?? "",
    importance:
      task?.importance ?? ("NORMAL" as TaskCreateRequest["importance"]),
    difficulty: (task?.difficulty ??
      ((DIFFICULTY_LEVELS as readonly string[]).includes(defaultDifficulty)
        ? defaultDifficulty
        : "MEDIUM")) as TaskCreateRequest["difficulty"],
  });

  // The first sprint is the default selection — shown via sprintValue
  // below so the form is usable as soon as options load.
  const sprintValue = form.sprint || sprints[0]?.id || "";

  const canSubmit =
    form.title.trim().length >= 3 &&
    (editing || (sprintValue !== "" && form.column !== ""));

  const submit = () => {
    if (!canSubmit) return;
    if (editing) {
      onUpdate({
        column: form.column || undefined,
        title: form.title.trim(),
        description: form.description,
        estimated_minutes: Number(form.estimated_minutes),
        acceptance_criteria: form.acceptance_criteria,
        importance: form.importance,
        difficulty: form.difficulty,
      });
    } else {
      onCreate({
        sprint: sprintValue,
        column: form.column || undefined,
        title: form.title.trim(),
        description: form.description,
        day: Number(form.day),
        estimated_minutes: Number(form.estimated_minutes),
        acceptance_criteria: form.acceptance_criteria,
        importance: form.importance,
        difficulty: form.difficulty,
      });
    }
  };

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>
            {editing ? t("board.editTaskTitle") : t("board.createTaskTitle")}
          </DialogTitle>
          <DialogDescription className="sr-only">
            {editing ? t("board.editTaskTitle") : t("board.createTaskTitle")}
          </DialogDescription>
        </DialogHeader>

        <div className="grid max-h-[55vh] grid-cols-1 gap-4 overflow-y-auto pr-1 sm:grid-cols-2">
          <div className="space-y-1">
            <Label htmlFor="tf-column">{t("board.column")}</Label>
            <select
              id="tf-column"
              value={form.column}
              onChange={(e) =>
                setForm({ ...form, column: e.target.value })
              }
              className={selectClass}
            >
              {columns.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                  {c.is_done ? ` · ${t("board.colDone")}` : ""}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1">
            <Label htmlFor="tf-sprint">{t("board.sprint")}</Label>
            {editing ? (
              <p className="flex h-10 items-center rounded-md border border-border bg-muted/50 px-3 text-sm text-muted-foreground">
                {t("board.sprint")} {task?.sprint_order} · {t("board.day")}{" "}
                {task?.day}
              </p>
            ) : sprintsLoading ? (
              <p className="flex h-10 items-center text-sm text-muted-foreground">
                {t("common.loading")}
              </p>
            ) : sprints.length === 0 ? (
              <div className="rounded-md border border-dashed border-border px-3 py-3 text-sm">
                <p className="text-muted-foreground">
                  {sprintsError
                    ? t("board.loadError")
                    : t("board.noSprintsHint")}
                </p>
                {!sprintsError && (
                  <Link
                    href={ROUTES.roadmap}
                    className="mt-1 inline-block text-sm font-medium text-primary underline-offset-4 hover:underline"
                  >
                    {t("board.goToRoadmap")}
                  </Link>
                )}
              </div>
            ) : (
              <select
                id="tf-sprint"
                value={sprintValue}
                onChange={(e) =>
                  setForm({ ...form, sprint: e.target.value })
                }
                className={selectClass}
              >
                {sprints.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.label}
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="space-y-1 sm:col-span-2">
            <Label htmlFor="tf-title">{t("board.editTitle")}</Label>
            <Input
              id="tf-title"
              value={form.title}
              maxLength={200}
              onChange={(e) =>
                setForm({ ...form, title: e.target.value })
              }
            />
          </div>

          {!editing && (
            <div className="space-y-1">
              <Label htmlFor="tf-day">{t("board.day")}</Label>
              <Input
                id="tf-day"
                type="number"
                min={1}
                max={365}
                value={form.day}
                onChange={(e) =>
                  setForm({ ...form, day: Number(e.target.value) })
                }
              />
            </div>
          )}

          <div className="space-y-1">
            <Label htmlFor="tf-minutes">{t("board.minutesLabel")}</Label>
            <Input
              id="tf-minutes"
              type="number"
              min={5}
              max={480}
              value={form.estimated_minutes}
              onChange={(e) =>
                setForm({
                  ...form,
                  estimated_minutes: Number(e.target.value),
                })
              }
            />
          </div>

          <div className="space-y-1">
            <Label htmlFor="tf-importance">{t("board.importance")}</Label>
            <select
              id="tf-importance"
              value={form.importance}
              onChange={(e) =>
                setForm({
                  ...form,
                  importance:
                    e.target.value as TaskCreateRequest["importance"],
                })
              }
              className={selectClass}
            >
              {IMPORTANCE_LEVELS.map((level) => (
                <option key={level} value={level}>
                  {importanceLabel(level)}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1">
            <Label htmlFor="tf-difficulty">{t("board.difficulty")}</Label>
            <select
              id="tf-difficulty"
              value={form.difficulty}
              onChange={(e) =>
                setForm({
                  ...form,
                  difficulty:
                    e.target.value as TaskCreateRequest["difficulty"],
                })
              }
              className={selectClass}
            >
              {DIFFICULTY_LEVELS.map((level) => (
                <option key={level} value={level}>
                  {difficultyLabel(level)}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1 sm:col-span-2">
            <Label htmlFor="tf-desc">{t("board.descriptionLabel")}</Label>
            <Textarea
              id="tf-desc"
              rows={3}
              value={form.description}
              onChange={(e) =>
                setForm({ ...form, description: e.target.value })
              }
            />
          </div>

          <div className="space-y-1 sm:col-span-2">
            <Label htmlFor="tf-acceptance">
              {t("board.acceptanceLabel")}
            </Label>
            <Textarea
              id="tf-acceptance"
              rows={2}
              value={form.acceptance_criteria}
              onChange={(e) =>
                setForm({
                  ...form,
                  acceptance_criteria: e.target.value,
                })
              }
            />
          </div>
        </div>

        {editing && (
          <p className="text-xs text-muted-foreground">
            {t("board.sprintDayReadOnly")}
          </p>
        )}
        {error && (
          <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
            {editing ? t("board.updateError") : t("board.createError")}
          </p>
        )}

        <DialogFooter>
          <Button variant="ghost" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button disabled={pending || !canSubmit} onClick={submit}>
            {pending
              ? t("board.saving")
              : editing
                ? t("board.saveTask")
                : t("board.createTask")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function TaskBoard({
  learnerId,
  learnerName,
}: {
  learnerId?: string;
  learnerName?: string;
}) {
  const tasksQuery = useBoardTasks(learnerId);
  const sprintsQuery = useBoardSprints(learnerId);
  const columnsQuery = useBoardColumns(learnerId);
  const update = useUpdateTask(learnerId);
  const create = useCreateTask();
  const createColumn = useCreateColumn(learnerId);
  const updateColumn = useUpdateColumn();
  const deleteColumn = useDeleteColumn();
  // Goal prefs only apply to the learner's own board — /goals/me/ is
  // caller-scoped, so a mentor viewing a learner gets safe fallbacks and
  // the backend still applies the learner's goal defaults server-side.
  const goalQuery = useMyGoal();
  const ownBoard = learnerId == null;
  const defaultTaskMinutes =
    ownBoard && goalQuery.data?.default_task_minutes
      ? goalQuery.data.default_task_minutes
      : 30;
  const defaultTaskDifficulty =
    ownBoard && goalQuery.data?.default_task_difficulty
      ? goalQuery.data.default_task_difficulty
      : "MEDIUM";
  const [selected, setSelected] = useState<BoardTask | null>(null);
  const [editing, setEditing] = useState<BoardTask | null>(null);
  const [creating, setCreating] = useState(false);
  const [columnDialog, setColumnDialog] = useState<{
    column: BoardColumn | null;
  } | null>(null);
  const [activeCol, setActiveCol] = useState<string | null>(null);
  const [dragging, setDragging] = useState<BoardTask | null>(null);
  const [dropCol, setDropCol] = useState<string | null>(null);
  const [previewColumnItems, setPreviewColumnItems] =
    useState<ColumnItems | null>(null);
  const [overlayWidth, setOverlayWidth] = useState<number | undefined>();
  const [pendingIds, setPendingIds] = useState<ReadonlySet<string>>(new Set());
  const pendingRef = useRef<Set<string>>(new Set());
  const dragEndAtRef = useRef(0);
  const [reduceMotion] = useState(
    () =>
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 8 } }),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
      // Space lifts/drops; Enter stays free to open the detail dialog.
      keyboardCodes: { start: ["Space"], cancel: ["Escape"], end: ["Space"] },
    }),
  );

  const tasks = useMemo(() => tasksQuery.data ?? [], [tasksQuery.data]);
  const columns = useMemo(
    () => columnsQuery.data ?? [],
    [columnsQuery.data],
  );
  const columnIds = useMemo(
    () => new Set(columns.map((c) => c.id)),
    [columns],
  );

  const taskById = useMemo(
    () => new Map(tasks.map((task) => [task.id, task])),
    [tasks],
  );

  /** Column a task belongs to; falls back to status-derived canonical
   * column if the stored reference is missing from the loaded board. */
  const columnIdForTask = (task: BoardTask): string => {
    if (task.column && columnIds.has(task.column)) return task.column;
    const done = columns.find((c) => c.is_done);
    const first = columns[0];
    if (task.status === "DONE" && done) return done.id;
    if (task.status === "TODO" && first) return first.id;
    const middle = columns.find((c) => !c.is_done && c.id !== first?.id);
    return middle?.id ?? done?.id ?? first?.id ?? "";
  };

  const baseColumnItems = useMemo<ColumnItems>(() => {
    const items: ColumnItems = {};
    for (const col of columns) items[col.id] = [];
    for (const task of tasks) {
      const colId = columnIdForTask(task);
      if (colId) (items[colId] ??= []).push(task.id);
    }
    return items;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tasks, columns, columnIds]);

  const displayColumnItems = previewColumnItems ?? baseColumnItems;

  const displayGrouped = useMemo(() => {
    const map = new Map<string, BoardTask[]>();
    for (const col of columns) {
      map.set(
        col.id,
        (displayColumnItems[col.id] ?? [])
          .map((id) => taskById.get(id))
          .filter((task): task is BoardTask => task !== undefined),
      );
    }
    return map;
  }, [displayColumnItems, taskById, columns]);

  // Fall back to the first column when the remembered tab is gone.
  const effectiveActiveCol =
    activeCol && columnIds.has(activeCol) ? activeCol : columns[0]?.id;

  const isPending = (id: string) => pendingIds.has(id);

  const patchTask = (
    task: BoardTask,
    data: TaskUpdateRequest,
    callbacks?: { onSuccess?: () => void; onSettled?: () => void },
  ) => {
    if (pendingRef.current.has(task.id)) return;
    pendingRef.current.add(task.id);
    setPendingIds(new Set(pendingRef.current));
    update.mutate(
      { id: task.id, data },
      {
        onSuccess: () => callbacks?.onSuccess?.(),
        onSettled: () => {
          pendingRef.current.delete(task.id);
          setPendingIds(new Set(pendingRef.current));
          callbacks?.onSettled?.();
        },
      },
    );
  };

  const moveTaskToColumn = (task: BoardTask, columnId: string) => {
    if (columnId === columnIdForTask(task)) return;
    patchTask(task, { column: columnId });
  };

  const onDragStart = (event: DragStartEvent) => {
    const task = tasks.find((t) => t.id === event.active.id);
    if (!task) return;
    setDragging(task);
    setPreviewColumnItems(displayColumnItems);
    setDropCol(null);
    setOverlayWidth(event.active.rect.current.initial?.width);
  };

  const onDragOver = (event: DragOverEvent) => {
    const overId = event.over?.id;
    const targetColumn =
      overId == null
        ? undefined
        : resolveDropColumn(overId, displayColumnItems);
    setDropCol(targetColumn ?? null);
    if (!dragging || overId == null || !targetColumn) {
      return;
    }

    const activeId = String(event.active.id);
    setPreviewColumnItems((current) => {
      const currentItems = current ?? displayColumnItems;
      if (String(overId) === activeId) return currentItems;
      const resolvedColumn = resolveDropColumn(overId, currentItems);
      if (!resolvedColumn) return currentItems;

      const withoutActive = removeColumnItem(currentItems, activeId);
      const targetItems = withoutActive[resolvedColumn] ?? [];
      let insertIndex = targetItems.length;
      if (overId !== activeId && !(overId in currentItems)) {
        const overIndex = targetItems.indexOf(String(overId));
        if (overIndex >= 0) {
          const overRect = event.over?.rect;
          const translated =
            event.active.rect.current.translated ??
            event.active.rect.current.initial;
          const placeAfter = Boolean(
            overRect &&
              translated &&
              translated.top + translated.height / 2 >
                overRect.top + overRect.height / 2,
          );
          insertIndex = overIndex + (placeAfter ? 1 : 0);
        }
      }
      return moveColumnItem(
        currentItems,
        activeId,
        resolvedColumn,
        insertIndex,
      );
    });
  };

  const onDragEnd = (event: DragEndEvent) => {
    const task = tasks.find((t) => t.id === event.active.id);
    const overId = event.over?.id;
    dragEndAtRef.current = Date.now();
    setDragging(null);
    setDropCol(null);

    if (!task || overId == null) {
      setPreviewColumnItems(null);
      return;
    }

    const targetColumn = resolveDropColumn(overId, displayColumnItems);
    if (
      !targetColumn ||
      targetColumn === columnIdForTask(task) ||
      pendingRef.current.has(task.id)
    ) {
      setPreviewColumnItems(null);
      return;
    }

    patchTask(
      task,
      { column: targetColumn },
      { onSettled: () => setPreviewColumnItems(null) },
    );
  };

  const onDragCancel = () => {
    setDragging(null);
    setDropCol(null);
    setPreviewColumnItems(null);
    dragEndAtRef.current = Date.now();
  };

  // A drag ends with a click event on the card — swallow that one click so
  // dropping a task doesn't also open its detail dialog.
  const wasRecentDrag = () => Date.now() - dragEndAtRef.current < 250;

  // Sprint options come from the approved roadmap itself — not from
  // existing tasks — so weeks with zero tasks are still selectable.
  const sprints = useMemo(
    () =>
      (sprintsQuery.data ?? []).map((s) => ({
        id: s.id,
        label: s.title || `${t("board.sprint")} ${s.order}`,
      })),
    [sprintsQuery.data],
  );

  const columnDialogError = (() => {
    const err =
      createColumn.error ?? updateColumn.error ?? deleteColumn.error;
    if (!err) return null;
    if (err instanceof ApiError && err.code === "column_name_taken") {
      return t("board.columnNameTaken");
    }
    return t("board.columnSaveError");
  })();

  const columnActionPending =
    createColumn.isPending || updateColumn.isPending || deleteColumn.isPending;

  const submitColumn = (data: {
    name: string;
    color: BoardColumnColor;
  }) => {
    if (columnDialog?.column) {
      updateColumn.mutate(
        { id: columnDialog.column.id, data },
        { onSuccess: () => setColumnDialog(null) },
      );
    } else {
      createColumn.mutate(data, {
        onSuccess: () => setColumnDialog(null),
      });
    }
  };

  const moveColumn = (column: BoardColumn, direction: -1 | 1) => {
    updateColumn.mutate({
      id: column.id,
      data: { position: column.position + direction },
    });
  };

  const removeColumn = (column: BoardColumn) => {
    deleteColumn.mutate(column.id);
  };

  const doneColumnId = columns.find((c) => c.is_done)?.id;
  const doneCount = doneColumnId
    ? (displayGrouped.get(doneColumnId)?.length ?? 0)
    : 0;

  const boardLoading = tasksQuery.isLoading || columnsQuery.isLoading;
  const boardError = tasksQuery.isError || columnsQuery.isError;

  const header = (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <BoardHeader
        learnerName={learnerName}
        done={doneCount}
        total={tasks.length}
      />
      <div className="flex items-center gap-2">
        {columnDialogError &&
          !columnDialog && (
            <p className="text-sm text-destructive">{columnDialogError}</p>
          )}
        <Button
          variant="outline"
          onClick={() => setColumnDialog({ column: null })}
        >
          <Plus className="mr-1.5 h-4 w-4" aria-hidden="true" />
          {t("board.addColumn")}
        </Button>
        <Button onClick={() => setCreating(true)}>{t("board.newTask")}</Button>
      </div>
    </div>
  );

  if (boardLoading) {
    return (
      <div className="space-y-6">
        <BoardHeader learnerName={learnerName} />
        <BoardSkeleton columns={columns.length || 3} />
      </div>
    );
  }

  if (boardError) {
    return (
      <div className="space-y-6">
        <BoardHeader learnerName={learnerName} />
        <Card>
          <CardContent className="flex flex-col items-start gap-3 py-8">
            <p className="text-sm text-muted-foreground">
              {t("board.loadError")}
            </p>
            <Button
              variant="outline"
              onClick={() => {
                tasksQuery.refetch();
                columnsQuery.refetch();
              }}
              disabled={tasksQuery.isFetching || columnsQuery.isFetching}
            >
              {tasksQuery.isFetching || columnsQuery.isFetching
                ? t("common.loading")
                : t("common.retry")}
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  const formDialog = (
    <TaskFormDialog
      key={editing?.id ?? (creating ? "create" : "closed")}
      mode={editing ? "edit" : "create"}
      task={editing}
      open={creating || editing !== null}
      columns={columns}
      sprints={sprints}
      sprintsLoading={sprintsQuery.isLoading}
      sprintsError={sprintsQuery.isError}
      pending={create.isPending || update.isPending}
      error={create.isError || update.isError}
      defaultMinutes={defaultTaskMinutes}
      defaultDifficulty={defaultTaskDifficulty}
      onCreate={(data) =>
        create.mutate(data, {
          onSuccess: () => {
            setCreating(false);
            setEditing(null);
          },
        })
      }
      onUpdate={(data) => {
        if (!editing) return;
        patchTask(editing, data, {
          onSuccess: () => setEditing(null),
        });
      }}
      onClose={() => {
        setCreating(false);
        setEditing(null);
      }}
    />
  );

  const columnFormDialog = columnDialog ? (
    <ColumnFormDialog
      key={columnDialog.column?.id ?? "new"}
      column={columnDialog.column}
      pending={columnActionPending}
      error={columnDialogError}
      onSubmit={submitColumn}
      onClose={() => setColumnDialog(null)}
    />
  ) : null;

  const detailDialog = (
    <TaskDetailDialog
      task={selected}
      columns={columns}
      pending={selected ? isPending(selected.id) : false}
      updateError={update.isError}
      onMove={(task, columnId) => moveTaskToColumn(task, columnId)}
      onEdit={(task) => {
        setSelected(null);
        setEditing(task);
      }}
      onClose={() => setSelected(null)}
    />
  );

  if (tasks.length === 0) {
    return (
      <div className="space-y-6">
        {header}
        <Card>
          <CardContent className="flex flex-col items-start gap-3 py-10">
            <h2 className="text-lg font-semibold">{t("board.emptyTitle")}</h2>
            <p className="text-sm text-muted-foreground">
              {t("board.emptyBody")}
            </p>
            {sprints.length > 0 ? (
              <Button onClick={() => setCreating(true)}>
                {t("board.newTask")}
              </Button>
            ) : (
              <Button asChild>
                <Link href={ROUTES.dashboard}>{t("board.goToDashboard")}</Link>
              </Button>
            )}
          </CardContent>
        </Card>
        {formDialog}
        {columnFormDialog}
        {detailDialog}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {header}

      {update.isError && !editing && (
        <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {t("board.updateError")}
        </p>
      )}

      {/* Mobile column filter */}
      <div
        className="flex gap-2 overflow-x-auto pb-1 lg:hidden"
        role="tablist"
        aria-label={t("board.filterLabel")}
      >
        {columns.map((col) => (
          <button
            key={col.id}
            type="button"
            role="tab"
            aria-selected={effectiveActiveCol === col.id}
            onClick={() => setActiveCol(col.id)}
            className={cn(
              "min-h-[44px] shrink-0 rounded-full border px-4 text-sm font-medium transition-colors",
              effectiveActiveCol === col.id
                ? "border-primary bg-primary/10 text-primary"
                : "border-border text-muted-foreground",
            )}
          >
            {col.name} ({displayGrouped.get(col.id)?.length ?? 0})
          </button>
        ))}
      </div>

      <DndContext
        sensors={sensors}
        collisionDetection={closestCorners}
        onDragStart={onDragStart}
        onDragOver={onDragOver}
        onDragEnd={onDragEnd}
        onDragCancel={onDragCancel}
      >
        <div className="flex items-start gap-4 overflow-x-auto pb-2">
          {columns.map((col, index) => {
            const items = displayGrouped.get(col.id) ?? [];
            return (
              <div
                key={col.id}
                className={cn(
                  col.id !== effectiveActiveCol && "hidden lg:block",
                )}
              >
                <TaskColumn
                  column={col}
                  index={index}
                  total={columns.length}
                  tasks={items}
                  dropTarget={dropCol === col.id}
                  isPending={isPending}
                  onOpenTask={setSelected}
                  wasRecentDrag={wasRecentDrag}
                  onEditColumn={(c) => setColumnDialog({ column: c })}
                  onMoveColumn={moveColumn}
                  onDeleteColumn={removeColumn}
                  columnActionPending={columnActionPending}
                />
              </div>
            );
          })}
          <button
            type="button"
            onClick={() => setColumnDialog({ column: null })}
            className="flex min-h-[140px] w-72 shrink-0 flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-border text-sm font-medium text-muted-foreground transition-colors hover:border-primary/50 hover:text-primary focus-visible:outline-2 focus-visible:outline-ring"
          >
            <Plus className="h-5 w-5" aria-hidden="true" />
            {t("board.addColumn")}
          </button>
        </div>

        <DragOverlay
          dropAnimation={{
            duration: reduceMotion ? 0 : 220,
            easing: "cubic-bezier(0.2, 0, 0, 1)",
          }}
        >
          {dragging ? (
            <div
              style={overlayWidth ? { width: overlayWidth } : undefined}
              className={cn(
                "w-72 cursor-grabbing rounded-xl border p-3.5 shadow-xl ring-1 ring-primary/20 motion-safe:scale-[1.03]",
                taskCardChromeClass(dragging.importance, dragging.difficulty),
              )}
            >
              <TaskCardView task={dragging} />
            </div>
          ) : null}
        </DragOverlay>
      </DndContext>

      {detailDialog}
      {formDialog}
      {columnFormDialog}
    </div>
  );
}

function BoardHeader({
  learnerName,
  done,
  total,
}: {
  learnerName?: string;
  done?: number;
  total?: number;
}) {
  return (
    <div>
      <PageHeader
        title={t("board.title")}
        description={
          learnerName
            ? t("board.viewingLearner").replace("{name}", learnerName)
            : t("board.subtitle")
        }
      />
      {total != null && total > 0 && (
        <p className="mt-1 inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
          <CheckCircle2 className="h-3.5 w-3.5 text-success" aria-hidden="true" />
          {t("board.tasksSummary")
            .replace("{done}", String(done ?? 0))
            .replace("{total}", String(total))}
        </p>
      )}
    </div>
  );
}
