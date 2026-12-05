import { t } from "@/lib/i18n/messages/en";
import { cn } from "@/lib/utils";

export const IMPORTANCE_LEVELS = [
  "LOW",
  "NORMAL",
  "HIGH",
  "CRITICAL",
] as const;
export type TaskImportance = (typeof IMPORTANCE_LEVELS)[number];

export const DIFFICULTY_LEVELS = ["EASY", "MEDIUM", "HARD"] as const;
export type TaskDifficulty = (typeof DIFFICULTY_LEVELS)[number];

const IMPORTANCE_LABEL: Record<TaskImportance, string> = {
  LOW: "board.importanceLow",
  NORMAL: "board.importanceNormal",
  HIGH: "board.importanceHigh",
  CRITICAL: "board.importanceCritical",
};

const DIFFICULTY_LABEL: Record<TaskDifficulty, string> = {
  EASY: "board.difficultyEasy",
  MEDIUM: "board.difficultyMedium",
  HARD: "board.difficultyHard",
};

export function importanceLabel(value: string): string {
  return t(
    IMPORTANCE_LABEL[value as TaskImportance] ?? "board.importanceNormal",
  );
}

export function difficultyLabel(value: string): string {
  return t(DIFFICULTY_LABEL[value as TaskDifficulty] ?? "board.difficultyMedium");
}

const IMPORTANCE_DOT: Record<TaskImportance, string> = {
  LOW: "bg-muted-foreground/50",
  NORMAL: "bg-primary",
  HIGH: "bg-accent",
  CRITICAL: "bg-destructive",
};

export function importanceDotClass(value: string): string {
  return IMPORTANCE_DOT[value as TaskImportance] ?? "bg-muted-foreground/50";
}

/** Card surface tint driven by importance (Part D). */
const IMPORTANCE_SURFACE: Record<TaskImportance, string> = {
  LOW: "bg-muted/40",
  NORMAL: "bg-card",
  HIGH: "bg-primary/[0.07]",
  CRITICAL: "bg-destructive/[0.08]",
};

export function importanceSurfaceClass(value: string): string {
  return IMPORTANCE_SURFACE[value as TaskImportance] ?? "bg-card";
}

/** Border emphasis driven by difficulty (Part D). */
const DIFFICULTY_BORDER: Record<TaskDifficulty, string> = {
  EASY: "border-border/60",
  MEDIUM: "border-border",
  HARD: "border-2 border-primary/50",
};

export function difficultyBorderClass(value: string): string {
  return DIFFICULTY_BORDER[value as TaskDifficulty] ?? "border-border";
}

/** Combined card chrome for board cards and dashboard emphasis. */
export function taskCardChromeClass(
  importance: string | null | undefined,
  difficulty: string | null | undefined,
): string {
  return cn(
    importanceSurfaceClass(importance ?? "NORMAL"),
    difficultyBorderClass(difficulty ?? "MEDIUM"),
  );
}
