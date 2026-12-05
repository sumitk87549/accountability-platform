"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect, useMemo, useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";

import { Badge } from "@/components/ui/badge";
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
import type { CheckIn } from "@/features/checkins/api";
import {
  useCheckins,
  useSubmitCheckin,
} from "@/features/checkins/hooks";
import { t } from "@/lib/i18n/messages/en";
import { ErrorState } from "@/components/feedback";
import { cn } from "@/lib/utils";

const MAX_REPORT_AGE_DAYS = 90;

function localToday(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function shiftDays(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00`);
  d.setDate(d.getDate() + days);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

const OLDEST_DATE = shiftDays(localToday(), -MAX_REPORT_AGE_DAYS);

const schema = z.object({
  report_date: z
    .string()
    .regex(/^\d{4}-\d{2}-\d{2}$/, t("checkin.validation.dateRequired"))
    .refine((v) => v <= localToday(), t("checkin.validation.dateFuture"))
    .refine((v) => v >= OLDEST_DATE, t("checkin.validation.dateTooOld")),
  yesterday_accomplishments: z
    .string()
    .trim()
    .min(1, t("checkin.validation.yesterdayRequired")),
  today_plan: z
    .string()
    .trim()
    .min(1, t("checkin.validation.todayRequired")),
  blockers: z.string(),
  proof_url: z
    .string()
    .refine(
      (v) => v === "" || /^https?:\/\/\S+$/i.test(v),
      t("checkin.validation.proofInvalid"),
    ),
});

type FormValues = z.infer<typeof schema>;

export function CheckinSection() {
  const listQuery = useCheckins();
  const submit = useSubmitCheckin();
  const [notice, setNotice] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const checkins = useMemo(() => listQuery.data ?? [], [listQuery.data]);
  const byDate = useMemo(
    () => new Map(checkins.map((c) => [c.report_date, c])),
    [checkins],
  );

  const {
    register,
    handleSubmit,
    reset,
    control,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      report_date: localToday(),
      yesterday_accomplishments: "",
      today_plan: "",
      blockers: "",
      proof_url: "",
    },
  });

  const reportDate = useWatch({ control, name: "report_date" });
  const selected = reportDate ? byDate.get(reportDate) : undefined;
  const isLate = reportDate !== "" && reportDate < localToday();

  // Load an existing check-in whenever the selected date has one.
  useEffect(() => {
    if (!selected) return;
    reset({
      report_date: selected.report_date,
      yesterday_accomplishments: selected.yesterday_accomplishments,
      today_plan: selected.today_plan,
      blockers: selected.blockers,
      proof_url: selected.proof_url,
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected?.id]);

  const onSubmit = async (values: FormValues) => {
    setNotice(null);
    setFormError(null);
    try {
      if (selected) {
        await submit.mutateAsync({
          id: selected.id,
          data: {
            report_date: values.report_date,
            yesterday_accomplishments: values.yesterday_accomplishments,
            today_plan: values.today_plan,
            blockers: values.blockers,
            proof_url: values.proof_url,
          },
        });
        setNotice(t("checkin.successUpdate"));
      } else {
        await submit.mutateAsync({ data: values });
        setNotice(t("checkin.successCreate"));
      }
    } catch {
      setFormError(t("checkin.submitError"));
    }
  };

  const loading = listQuery.isLoading;
  const loadFailed = listQuery.isError;

  if (loading) {
    return (
      <Card aria-busy="true" aria-label={t("common.loading")}>
        <CardHeader>
          <Skeleton className="h-6 w-40" />
          <Skeleton className="h-4 w-64" />
        </CardHeader>
        <CardContent className="space-y-4">
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-10 w-32" />
        </CardContent>
      </Card>
    );
  }

  if (loadFailed) {
    return (
      <ErrorState
        message={t("checkin.loadError")}
        onRetry={() => listQuery.refetch()}
        retrying={listQuery.isFetching}
      />
    );
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("checkin.title")}</CardTitle>
          <p className="text-sm text-muted-foreground">
            {t("checkin.subtitle")}
          </p>
        </CardHeader>
        <CardContent>
          <form
            onSubmit={handleSubmit(onSubmit)}
            className="space-y-4"
            noValidate
          >
            <div className="space-y-2">
              <Label htmlFor="checkin-date">{t("checkin.dateLabel")}</Label>
              <div className="flex flex-wrap items-center gap-2">
                <Input
                  id="checkin-date"
                  type="date"
                  min={OLDEST_DATE}
                  max={localToday()}
                  className="w-44"
                  {...register("report_date")}
                />
                {isLate && <Badge variant="warning">{t("checkin.lateBadge")}</Badge>}
                {selected && (
                  <span className="text-xs text-muted-foreground">
                    {t("checkin.existsForDate")}
                  </span>
                )}
              </div>
              {errors.report_date && (
                <p className="text-sm text-destructive">
                  {errors.report_date.message}
                </p>
              )}
            </div>

            <div className="space-y-2">
              <Label htmlFor="checkin-yesterday">
                {t("checkin.yesterdayLabel")}
              </Label>
              <Textarea
                id="checkin-yesterday"
                rows={3}
                placeholder={t("checkin.yesterdayPlaceholder")}
                {...register("yesterday_accomplishments")}
              />
              {errors.yesterday_accomplishments && (
                <p className="text-sm text-destructive">
                  {errors.yesterday_accomplishments.message}
                </p>
              )}
            </div>

            <div className="space-y-2">
              <Label htmlFor="checkin-today">{t("checkin.todayLabel")}</Label>
              <Textarea
                id="checkin-today"
                rows={3}
                placeholder={t("checkin.todayPlaceholder")}
                {...register("today_plan")}
              />
              {errors.today_plan && (
                <p className="text-sm text-destructive">
                  {errors.today_plan.message}
                </p>
              )}
            </div>

            <div className="space-y-2">
              <Label htmlFor="checkin-blockers">
                {t("checkin.blockersLabel")}
              </Label>
              <Textarea
                id="checkin-blockers"
                rows={2}
                placeholder={t("checkin.blockersPlaceholder")}
                {...register("blockers")}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="checkin-proof">{t("checkin.proofLabel")}</Label>
              <Input
                id="checkin-proof"
                type="url"
                inputMode="url"
                placeholder={t("checkin.proofPlaceholder")}
                {...register("proof_url")}
              />
              {errors.proof_url && (
                <p className="text-sm text-destructive">
                  {errors.proof_url.message}
                </p>
              )}
            </div>

            {formError && (
              <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {formError}
              </p>
            )}
            {notice && (
              <p className="rounded-md bg-primary/10 px-3 py-2 text-sm text-primary">
                {notice}
              </p>
            )}

            <Button type="submit" disabled={isSubmitting || submit.isPending}>
              {isSubmitting || submit.isPending
                ? t("checkin.submitting")
                : selected
                  ? t("checkin.update")
                  : t("checkin.submit")}
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("checkin.historyTitle")}</CardTitle>
        </CardHeader>
        <CardContent>
          {checkins.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              {t("checkin.historyEmpty")}
            </p>
          ) : (
            <ul className="divide-y divide-border">
              {checkins.map((c: CheckIn) => (
                <li key={c.id} className="py-3 first:pt-0 last:pb-0">
                  <button
                    type="button"
                    onClick={() => {
                      setValue("report_date", c.report_date);
                      setNotice(null);
                    }}
                    className={cn(
                      "w-full rounded-md text-left transition-colors",
                      "hover:bg-muted/60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-medium">
                        {c.report_date}
                      </span>
                      <span className="text-xs text-muted-foreground">
                        {c.today_plan.slice(0, 80)}
                        {c.today_plan.length > 80 ? "…" : ""}
                      </span>
                    </div>
                    <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">
                      {c.yesterday_accomplishments}
                    </p>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
