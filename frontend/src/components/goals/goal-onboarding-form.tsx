"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { CheckCircle2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useForm, type UseFormRegister } from "react-hook-form";
import { z } from "zod";

import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { ApiError } from "@/lib/api";
import { ROUTES } from "@/lib/constants";
import { useMyGoal, useSaveGoal } from "@/features/goals/hooks";
import type { Goal } from "@/features/goals/api";
import { t } from "@/lib/i18n/messages/en";

const LEVELS = ["BEGINNER", "INTERMEDIATE", "ADVANCED"] as const;
const SLOTS = ["MORNING", "AFTERNOON", "EVENING", "FLEXIBLE"] as const;
const LANGUAGES = ["ENGLISH", "HINDI"] as const;
const DURATION_UNITS = ["DAYS", "MONTHS"] as const;
const DIFFICULTIES = ["EASY", "MEDIUM", "HARD"] as const;
const DAYS_PER_MONTH = 30;
const MAX_DURATION_DAYS = 365;

const schema = z
  .object({
    title: z
      .string()
      .trim()
      .min(3, t("onboarding.validation.titleTooShort"))
      .max(200, t("onboarding.validation.titleTooLong")),
    description: z
      .string()
      .max(2000, t("onboarding.validation.descriptionTooLong")),
    current_level: z.enum(LEVELS, {
      error: t("onboarding.validation.levelRequired"),
    }),
    daily_availability_minutes: z
      .number({ error: t("onboarding.validation.minutesRequired") })
      .int(t("onboarding.validation.minutesInvalid"))
      .min(1, t("onboarding.validation.minutesRange"))
      .max(1440, t("onboarding.validation.minutesRange")),
    target_duration: z
      .number({ error: t("onboarding.validation.durationRequired") })
      .int(t("onboarding.validation.durationInvalid"))
      .min(1, t("onboarding.validation.durationRange")),
    target_duration_unit: z.enum(DURATION_UNITS, {
      error: t("onboarding.validation.durationRequired"),
    }),
    preferred_session_slot: z.enum(SLOTS, {
      error: t("onboarding.validation.slotRequired"),
    }),
    preferred_language: z.enum(LANGUAGES, {
      error: t("onboarding.validation.languageRequired"),
    }),
    default_task_minutes: z
      .number({ error: t("onboarding.validation.taskMinutesRequired") })
      .int(t("onboarding.validation.taskMinutesInvalid"))
      .min(5, t("onboarding.validation.taskMinutesRange"))
      .max(240, t("onboarding.validation.taskMinutesRange")),
    default_task_difficulty: z.enum(DIFFICULTIES, {
      error: t("onboarding.validation.taskDifficultyRequired"),
    }),
  })
  .superRefine((values, ctx) => {
    const maxAmount =
      values.target_duration_unit === "MONTHS"
        ? Math.floor(MAX_DURATION_DAYS / DAYS_PER_MONTH)
        : MAX_DURATION_DAYS;
    if (values.target_duration > maxAmount) {
      ctx.addIssue({
        code: "custom",
        path: ["target_duration"],
        message: t("onboarding.validation.durationRange"),
      });
    }
  });

type FormValues = z.infer<typeof schema>;

const DEFAULT_VALUES: FormValues = {
  title: "",
  description: "",
  current_level: "BEGINNER",
  daily_availability_minutes: 30,
  target_duration: 1,
  target_duration_unit: "MONTHS",
  preferred_session_slot: "FLEXIBLE",
  preferred_language: "ENGLISH",
  default_task_minutes: 30,
  default_task_difficulty: "MEDIUM",
};

function toFormValues(goal: Goal): FormValues {
  const days = goal.target_duration_days;
  return {
    title: goal.title,
    description: goal.description,
    current_level: goal.current_level,
    daily_availability_minutes: goal.daily_availability_minutes,
    target_duration:
      days % DAYS_PER_MONTH === 0 ? days / DAYS_PER_MONTH : days,
    target_duration_unit:
      days % DAYS_PER_MONTH === 0 ? "MONTHS" : "DAYS",
    preferred_session_slot: goal.preferred_session_slot,
    preferred_language: goal.preferred_language,
    default_task_minutes: goal.default_task_minutes ?? 30,
    default_task_difficulty:
      (DIFFICULTIES as readonly string[]).includes(
        goal.default_task_difficulty ?? "",
      )
        ? (goal.default_task_difficulty as FormValues["default_task_difficulty"])
        : "MEDIUM",
  };
}

const LEVEL_OPTIONS = [
  { value: "BEGINNER", labelKey: "onboarding.levelBeginner" },
  { value: "INTERMEDIATE", labelKey: "onboarding.levelIntermediate" },
  { value: "ADVANCED", labelKey: "onboarding.levelAdvanced" },
] as const;

const SLOT_OPTIONS = [
  { value: "MORNING", labelKey: "onboarding.slotMorning" },
  { value: "AFTERNOON", labelKey: "onboarding.slotAfternoon" },
  { value: "EVENING", labelKey: "onboarding.slotEvening" },
  { value: "FLEXIBLE", labelKey: "onboarding.slotFlexible" },
] as const;

const LANGUAGE_OPTIONS = [
  { value: "ENGLISH", labelKey: "onboarding.languageEnglish" },
  { value: "HINDI", labelKey: "onboarding.languageHindi" },
] as const;

const DURATION_UNIT_OPTIONS = [
  { value: "DAYS", labelKey: "onboarding.durationUnitDays" },
  { value: "MONTHS", labelKey: "onboarding.durationUnitMonths" },
] as const;

const DIFFICULTY_OPTIONS = [
  { value: "EASY", labelKey: "board.difficultyEasy" },
  { value: "MEDIUM", labelKey: "board.difficultyMedium" },
  { value: "HARD", labelKey: "board.difficultyHard" },
] as const;

type ChoiceName =
  | "current_level"
  | "preferred_session_slot"
  | "preferred_language"
  | "target_duration_unit"
  | "default_task_difficulty";

function ChoiceChips({
  name,
  legend,
  options,
  register,
  error,
  className,
}: {
  name: ChoiceName;
  legend?: string;
  options: readonly { value: string; labelKey: string }[];
  register: UseFormRegister<FormValues>;
  error?: string;
  className?: string;
}) {
  return (
    <fieldset className="space-y-2">
      {legend && (
        <legend className="text-sm font-medium">{legend}</legend>
      )}
      <div className={className ?? "grid grid-cols-2 gap-2 sm:grid-cols-4"}>
        {options.map((option) => (
          <label key={option.value} className="cursor-pointer">
            <input
              type="radio"
              value={option.value}
              className="peer sr-only"
              {...register(name)}
            />
            <span className="flex min-h-[44px] items-center justify-center rounded-md border border-border bg-card px-3 py-2 text-center text-sm font-medium transition-colors hover:bg-muted peer-checked:border-primary peer-checked:bg-primary/10 peer-checked:text-primary peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-ring">
              {t(option.labelKey)}
            </span>
          </label>
        ))}
      </div>
      {error && <p className="text-sm text-destructive">{error}</p>}
    </fieldset>
  );
}

function OnboardingSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true" aria-label={t("common.loading")}>
      <div className="space-y-2">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-4 w-96 max-w-full" />
      </div>
      <Card>
        <CardContent className="space-y-6 pt-6">
          {[0, 1, 2].map((section) => (
            <div key={section} className="space-y-3">
              <Skeleton className="h-4 w-32" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}

export function GoalOnboarding({
  editRequested = false,
}: {
  editRequested?: boolean;
}) {
  const router = useRouter();
  const goalQuery = useMyGoal();
  const save = useSaveGoal();
  const [done, setDone] = useState(false);
  const [doneDest, setDoneDest] = useState<string | null>(null);
  const [wasEdit, setWasEdit] = useState(false);
  const goal = goalQuery.data ?? null;
  const isEdit = editRequested || goal !== null;

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: DEFAULT_VALUES,
  });

  useEffect(() => {
    if (goalQuery.data) reset(toFormValues(goalQuery.data));
  }, [goalQuery.data, reset]);

  const goToDoneDest = () => {
    router.push(doneDest ?? ROUTES.dashboard);
    router.refresh();
  };

  useEffect(() => {
    if (!done) return;
    const timer = setTimeout(goToDoneDest, 1600);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [done]);

  if (goalQuery.isLoading) return <OnboardingSkeleton />;

  if (goalQuery.isError) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>{t("onboarding.loadError")}</CardTitle>
        </CardHeader>
        <CardContent>
          <Button
            variant="outline"
            onClick={() => goalQuery.refetch()}
            disabled={goalQuery.isFetching}
          >
            {goalQuery.isFetching ? t("common.loading") : t("common.retry")}
          </Button>
        </CardContent>
      </Card>
    );
  }

  if (done) {
    return (
      <Card>
        <CardContent className="flex flex-col items-center gap-4 py-12 text-center">
          <CheckCircle2 className="h-10 w-10 text-primary" aria-hidden />
          <div className="space-y-1">
            <h2 className="text-lg font-semibold">
              {t("onboarding.successTitle")}
            </h2>
            <p className="text-sm text-muted-foreground">
              {wasEdit
                ? t("onboarding.successEditMessage")
                : t("onboarding.successMessage")}
            </p>
          </div>
          <Button onClick={goToDoneDest}>{t("onboarding.continue")}</Button>
        </CardContent>
      </Card>
    );
  }

  const onSubmit = handleSubmit((values) => {
    save.mutate(
      { goal, data: values },
      {
        onSuccess: (_updated, variables) => {
          // Updates return to the goal overview; creates keep the
          // existing dashboard flow.
          const edited = Boolean(variables.goal) || editRequested;
          setWasEdit(edited);
          setDoneDest(edited ? ROUTES.goal : ROUTES.dashboard);
          setDone(true);
        },
      }
    );
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title={isEdit ? t("onboarding.editTitle") : t("onboarding.title")}
        description={isEdit ? t("onboarding.editSubtitle") : t("onboarding.subtitle")}
      />

      <Card>
        <CardContent className="pt-6">
          <form onSubmit={onSubmit} className="space-y-8" noValidate>
            <section className="space-y-4">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
                {t("onboarding.sectionGoal")}
              </h2>
              <div className="space-y-1.5">
                <Label htmlFor="title">{t("onboarding.goalTitleLabel")}</Label>
                <Input
                  id="title"
                  maxLength={200}
                  placeholder={t("onboarding.goalTitlePlaceholder")}
                  aria-describedby="title-hint"
                  {...register("title")}
                />
                <p id="title-hint" className="text-xs text-muted-foreground">
                  {t("onboarding.goalTitleHint")}
                </p>
                {errors.title && (
                  <p className="text-sm text-destructive">
                    {errors.title.message}
                  </p>
                )}
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="description">
                  {t("onboarding.descriptionLabel")}
                </Label>
                <Textarea
                  id="description"
                  maxLength={2000}
                  rows={3}
                  placeholder={t("onboarding.descriptionPlaceholder")}
                  {...register("description")}
                />
                {errors.description && (
                  <p className="text-sm text-destructive">
                    {errors.description.message}
                  </p>
                )}
              </div>
              <ChoiceChips
                name="current_level"
                legend={t("onboarding.levelLabel")}
                options={LEVEL_OPTIONS}
                register={register}
                error={errors.current_level?.message}
                className="grid grid-cols-1 gap-2 sm:grid-cols-3"
              />
            </section>

            <section className="space-y-4">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
                {t("onboarding.sectionPace")}
              </h2>
              <div className="space-y-1.5">
                <Label htmlFor="daily_availability_minutes">
                  {t("onboarding.minutesLabel")}
                </Label>
                <div className="flex items-center gap-3">
                  <Input
                    id="daily_availability_minutes"
                    type="number"
                    inputMode="numeric"
                    min={1}
                    max={1440}
                    className="w-32"
                    aria-describedby="minutes-hint"
                    {...register("daily_availability_minutes", {
                      valueAsNumber: true,
                    })}
                  />
                  <span className="text-sm text-muted-foreground">
                    {t("onboarding.minutesUnit")}
                  </span>
                </div>
                <p id="minutes-hint" className="text-xs text-muted-foreground">
                  {t("onboarding.minutesHint")}
                </p>
                {errors.daily_availability_minutes && (
                  <p className="text-sm text-destructive">
                    {errors.daily_availability_minutes.message}
                  </p>
                )}
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="target_duration">
                  {t("onboarding.durationLabel")}
                </Label>
                <div className="flex flex-wrap items-center gap-3">
                  <Input
                    id="target_duration"
                    type="number"
                    inputMode="numeric"
                    min={1}
                    max={365}
                    className="w-32"
                    aria-describedby="duration-hint"
                    {...register("target_duration", {
                      valueAsNumber: true,
                    })}
                  />
                  <div className="w-40">
                    <ChoiceChips
                      name="target_duration_unit"
                      legend=""
                      options={DURATION_UNIT_OPTIONS}
                      register={register}
                      error={errors.target_duration_unit?.message}
                      className="grid grid-cols-2 gap-2"
                    />
                  </div>
                </div>
                <p id="duration-hint" className="text-xs text-muted-foreground">
                  {t("onboarding.durationHint")}
                </p>
                {errors.target_duration && (
                  <p className="text-sm text-destructive">
                    {errors.target_duration.message}
                  </p>
                )}
              </div>
            </section>

            <section className="space-y-4">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
                {t("onboarding.sectionPreferences")}
              </h2>
              <ChoiceChips
                name="preferred_session_slot"
                legend={t("onboarding.slotLabel")}
                options={SLOT_OPTIONS}
                register={register}
                error={errors.preferred_session_slot?.message}
              />
              <ChoiceChips
                name="preferred_language"
                legend={t("onboarding.languageLabel")}
                options={LANGUAGE_OPTIONS}
                register={register}
                error={errors.preferred_language?.message}
                className="grid grid-cols-2 gap-2"
              />
              <div className="space-y-1.5">
                <Label htmlFor="default_task_minutes">
                  {t("onboarding.taskMinutesLabel")}
                </Label>
                <div className="flex items-center gap-3">
                  <Input
                    id="default_task_minutes"
                    type="number"
                    inputMode="numeric"
                    min={5}
                    max={240}
                    className="w-32"
                    aria-describedby="task-minutes-hint"
                    {...register("default_task_minutes", {
                      valueAsNumber: true,
                    })}
                  />
                  <span className="text-sm text-muted-foreground">
                    {t("onboarding.minutesUnit")}
                  </span>
                </div>
                <p
                  id="task-minutes-hint"
                  className="text-xs text-muted-foreground"
                >
                  {t("onboarding.taskMinutesHint")}
                </p>
                {errors.default_task_minutes && (
                  <p className="text-sm text-destructive">
                    {errors.default_task_minutes.message}
                  </p>
                )}
              </div>
              <ChoiceChips
                name="default_task_difficulty"
                legend={t("onboarding.taskDifficultyLabel")}
                options={DIFFICULTY_OPTIONS}
                register={register}
                error={errors.default_task_difficulty?.message}
                className="grid grid-cols-3 gap-2"
              />
            </section>

            {save.isError && (
              <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {save.error instanceof ApiError && save.error.status === 409
                  ? t("onboarding.conflictError")
                  : t("auth.genericError")}
              </p>
            )}

            <div className="flex justify-end">
              <Button type="submit" disabled={save.isPending}>
                {save.isPending
                  ? t("common.loading")
                  : goal
                    ? t("onboarding.submitUpdate")
                    : t("onboarding.submitCreate")}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
