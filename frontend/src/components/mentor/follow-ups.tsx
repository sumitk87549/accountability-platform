"use client";

import { useState } from "react";

import { ErrorStateBody } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useCreateFollowUp, useFollowUps } from "@/features/mentor/hooks";
import { t } from "@/lib/i18n/messages/en";

export function FollowUpsCard({ userId }: { userId: string }) {
  const followUps = useFollowUps(userId);
  const create = useCreateFollowUp(userId);
  const [note, setNote] = useState("");
  const [saveError, setSaveError] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = note.trim();
    if (!trimmed) return;
    setSaveError(false);
    try {
      await create.mutateAsync(trimmed);
      setNote("");
    } catch {
      setSaveError(true);
    }
  };

  const notes = followUps.data?.results ?? [];

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">
          {t("pacePartner.followups.title")}
        </CardTitle>
        <CardDescription>{t("pacePartner.followups.hint")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {followUps.isLoading ? (
          <div className="space-y-3">
            <Skeleton className="h-14 w-full" />
            <Skeleton className="h-14 w-full" />
          </div>
        ) : followUps.isError ? (
          <ErrorStateBody
            message={t("pacePartner.followups.loadError")}
            onRetry={() => followUps.refetch()}
            retrying={followUps.isFetching}
          />
        ) : notes.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            {t("pacePartner.followups.empty")}
          </p>
        ) : (
          <ul className="divide-y divide-border">
            {notes.map((n) => (
              <li key={n.id} className="py-3 first:pt-0 last:pb-0">
                <p className="whitespace-pre-wrap text-sm">{n.note}</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {t("pacePartner.followups.by")} {n.author_email} ·{" "}
                  {new Date(n.created_at).toLocaleString()}
                </p>
              </li>
            ))}
          </ul>
        )}

        <form onSubmit={onSubmit} className="space-y-2">
          <Textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder={t("pacePartner.followups.placeholder")}
            aria-label={t("pacePartner.followups.title")}
            rows={3}
            maxLength={4000}
          />
          {saveError && (
            <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {t("pacePartner.followups.saveError")}
            </p>
          )}
          <Button
            type="submit"
            disabled={create.isPending || !note.trim()}
          >
            {create.isPending
              ? t("pacePartner.followups.saving")
              : t("pacePartner.followups.submit")}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
