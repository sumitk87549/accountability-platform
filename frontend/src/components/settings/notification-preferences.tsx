"use client";

import { useState } from "react";
import { PauseCircle, PlayCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import type { NotificationPreference } from "@/features/notifications/api";
import {
  useNotificationPreferences,
  useSetRemindersPaused,
  useUpdateNotificationPreferences,
} from "@/features/notifications/hooks";
import { t } from "@/lib/i18n/messages/en";
import { cn } from "@/lib/utils";

const WEEKDAYS = [0, 1, 2, 3, 4, 5, 6] as const;

const selectClass =
  "flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground shadow-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-ring disabled:cursor-not-allowed disabled:opacity-50";

function timezones(): string[] {
  try {
    const supported = Intl.supportedValuesOf("timeZone");
    if (supported.length > 0) return supported;
  } catch {
    // Older browsers — fall through to a small curated list.
  }
  return ["Asia/Kolkata", "UTC", "America/New_York", "Europe/London"];
}

type Draft = {
  reminder_days: number[];
  reminder_time: string;
  reminder_timezone: string;
  checkin_enabled: boolean;
  task_enabled: boolean;
  inactivity_enabled: boolean;
};

type CategoryKey = "checkin_enabled" | "task_enabled" | "inactivity_enabled";

function toDraft(pref: NotificationPreference): Draft {
  return {
    reminder_days: [...(pref.reminder_days ?? [])],
    reminder_time: (pref.reminder_time ?? "09:00:00").slice(0, 5),
    reminder_timezone: pref.reminder_timezone ?? "Asia/Kolkata",
    checkin_enabled: pref.checkin_enabled ?? true,
    task_enabled: pref.task_enabled ?? true,
    inactivity_enabled: pref.inactivity_enabled ?? true,
  };
}

function PreferencesForm({ initial }: { initial: NotificationPreference }) {
  const [draft, setDraft] = useState<Draft>(() => toDraft(initial));
  const [saved, setSaved] = useState(false);
  const update = useUpdateNotificationPreferences();

  const toggleDay = (day: number) =>
    setDraft((d) => ({
      ...d,
      reminder_days: d.reminder_days.includes(day)
        ? d.reminder_days.filter((x) => x !== day)
        : [...d.reminder_days, day].sort((a, b) => a - b),
    }));

  const toggleCategory = (key: CategoryKey) =>
    setDraft((d) => ({ ...d, [key]: !d[key] }));

  const submit = () => {
    setSaved(false);
    update.mutate(
      {
        reminder_days: draft.reminder_days,
        reminder_time: draft.reminder_time,
        reminder_timezone: draft.reminder_timezone,
        checkin_enabled: draft.checkin_enabled,
        task_enabled: draft.task_enabled,
        inactivity_enabled: draft.inactivity_enabled,
      },
      { onSuccess: () => setSaved(true) },
    );
  };

  const categories: { key: CategoryKey; label: string; hint: string }[] = [
    { key: "checkin_enabled", label: t("settings.catCheckin"), hint: t("settings.catCheckinHint") },
    { key: "task_enabled", label: t("settings.catTask"), hint: t("settings.catTaskHint") },
    { key: "inactivity_enabled", label: t("settings.catInactivity"), hint: t("settings.catInactivityHint") },
  ];

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <Label>{t("settings.daysLabel")}</Label>
        <p className="text-xs text-muted-foreground">{t("settings.daysHint")}</p>
        <div className="flex flex-wrap gap-2" role="group" aria-label={t("settings.daysLabel")}>
          {WEEKDAYS.map((day) => {
            const active = draft.reminder_days.includes(day);
            return (
              <button
                key={day}
                type="button"
                aria-pressed={active}
                onClick={() => toggleDay(day)}
                className={cn(
                  "flex h-11 w-11 items-center justify-center rounded-md border text-sm font-medium transition-colors",
                  "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
                  active
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-border bg-card text-muted-foreground hover:bg-muted",
                )}
              >
                {t(`settings.dayShort.${day}`)}
              </button>
            );
          })}
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1">
          <Label htmlFor="pref-time">{t("settings.timeLabel")}</Label>
          <Input
            id="pref-time"
            type="time"
            value={draft.reminder_time}
            onChange={(e) =>
              setDraft({ ...draft, reminder_time: e.target.value })
            }
          />
          <p className="text-xs text-muted-foreground">{t("settings.timeHint")}</p>
        </div>
        <div className="space-y-1">
          <Label htmlFor="pref-tz">{t("settings.timezoneLabel")}</Label>
          <select
            id="pref-tz"
            className={selectClass}
            value={draft.reminder_timezone}
            onChange={(e) =>
              setDraft({ ...draft, reminder_timezone: e.target.value })
            }
          >
            {timezones().map((tz) => (
              <option key={tz} value={tz}>
                {tz.replace(/_/g, " ")}
              </option>
            ))}
          </select>
          <p className="text-xs text-muted-foreground">{t("settings.timezoneHint")}</p>
        </div>
      </div>

      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">{t("settings.categoriesLabel")}</legend>
        {categories.map((cat) => (
          <label
            key={cat.key}
            className="flex min-h-[44px] cursor-pointer items-start gap-3 rounded-md border border-border px-3 py-2.5 hover:bg-muted/50"
          >
            <input
              type="checkbox"
              className="mt-1 h-4 w-4 accent-primary"
              checked={Boolean(draft[cat.key])}
              onChange={() => toggleCategory(cat.key)}
            />
            <span>
              <span className="block text-sm font-medium">{cat.label}</span>
              <span className="block text-xs text-muted-foreground">{cat.hint}</span>
            </span>
          </label>
        ))}
      </fieldset>

      <div className="flex flex-wrap items-center gap-3">
        <Button onClick={submit} disabled={update.isPending}>
          {update.isPending ? t("settings.saving") : t("settings.save")}
        </Button>
        {saved && !update.isPending && (
          <span className="text-sm text-success">{t("settings.saved")}</span>
        )}
        {update.isError && (
          <span className="text-sm text-destructive">{t("settings.saveError")}</span>
        )}
      </div>
    </div>
  );
}

export function NotificationPreferences() {
  const prefs = useNotificationPreferences();
  const pause = useSetRemindersPaused();

  if (prefs.isLoading) {
    return (
      <Card>
        <CardHeader>
          <Skeleton className="h-5 w-40" />
          <Skeleton className="h-4 w-64" />
        </CardHeader>
        <CardContent className="space-y-4">
          <Skeleton className="h-11 w-full" />
          <Skeleton className="h-11 w-full" />
          <Skeleton className="h-11 w-full" />
        </CardContent>
      </Card>
    );
  }

  if (prefs.isError || !prefs.data) {
    return (
      <Card>
        <CardContent className="py-8 text-center text-sm text-muted-foreground">
          {t("settings.loadError")}
        </CardContent>
      </Card>
    );
  }

  const data = prefs.data;

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader className="flex-row items-start justify-between gap-4 space-y-0">
          <div>
            <CardTitle>{t("settings.remindersTitle")}</CardTitle>
            <CardDescription>{t("settings.remindersSubtitle")}</CardDescription>
          </div>
          <div className="flex items-center gap-2">
            {data.paused && (
              <Badge variant="secondary">{t("settings.pausedBadge")}</Badge>
            )}
            <Button
              variant={data.paused ? "default" : "outline"}
              size="sm"
              disabled={pause.isPending}
              onClick={() => pause.mutate(!data.paused)}
            >
              {data.paused ? (
                <>
                  <PlayCircle className="mr-1.5 h-4 w-4" aria-hidden="true" />
                  {t("settings.resume")}
                </>
              ) : (
                <>
                  <PauseCircle className="mr-1.5 h-4 w-4" aria-hidden="true" />
                  {t("settings.pause")}
                </>
              )}
            </Button>
          </div>
        </CardHeader>
        <CardContent className="pt-0">
          {data.paused && (
            <p className="text-sm text-muted-foreground">
              {t("settings.pauseHint")}
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardContent className="pt-6">
          <PreferencesForm initial={data} />
        </CardContent>
      </Card>
    </div>
  );
}
