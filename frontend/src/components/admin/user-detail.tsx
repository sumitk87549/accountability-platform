"use client";

import Link from "next/link";
import { useState } from "react";

import { ErrorState, ErrorStateBody } from "@/components/feedback";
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
import {
  useAdminMentors,
  useAdminUser,
  useAdminUserCheckins,
  useAdminUserFollowUps,
  useAssignMentor,
  useEndAssignment,
} from "@/features/admin/hooks";
import { t } from "@/lib/i18n/messages/en";

function LoadingCard() {
  return (
    <Card aria-busy="true" aria-label={t("common.loading")}>
      <CardContent className="space-y-3 py-6">
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} className="h-16 w-full" />
        ))}
      </CardContent>
    </Card>
  );
}

function ErrorCard({ onRetry }: { onRetry: () => void }) {
  return <ErrorState message={t("admin.detail.loadError")} onRetry={onRetry} />;
}

function AssignForm({ userId, currentMentorId }: {
  userId: string;
  currentMentorId: string | null;
}) {
  const mentors = useAdminMentors();
  const assign = useAssignMentor();
  const endAssignment = useEndAssignment();
  const [mentorId, setMentorId] = useState("");
  const [reason, setReason] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState(false);

  const mentorOptions = (mentors.data?.results ?? []).filter(
    (m) => m.is_active,
  );

  const onAssign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!mentorId) return;
    setError(false);
    setNotice(null);
    try {
      await assign.mutateAsync({
        user: userId,
        mentor: mentorId,
        reason,
      });
      setNotice(t("admin.detail.assignSuccess"));
      setReason("");
    } catch {
      setError(true);
    }
  };

  const onUnassign = async () => {
    setError(false);
    setNotice(null);
    try {
      await endAssignment.mutateAsync(userId);
      setNotice(t("admin.detail.assignSuccess"));
    } catch {
      setError(true);
    }
  };

  const busy = assign.isPending || endAssignment.isPending;
  return (
    <form onSubmit={onAssign} className="space-y-3">
      <div className="space-y-2">
        <Label htmlFor="assign-pacePartner">{t("admin.detail.selectPacePartner")}</Label>
        <select
          id="assign-pacePartner"
          value={mentorId}
          onChange={(e) => setMentorId(e.target.value)}
          className="flex h-10 w-full rounded-md border border-input bg-card px-3 text-sm text-foreground shadow-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-ring disabled:cursor-not-allowed disabled:opacity-50"
          required
        >
          <option value="" disabled>
            {t("admin.detail.selectPacePartner")}
          </option>
          {mentorOptions.map((m) => (
            <option key={m.id} value={m.id}>
              {m.email}
            </option>
          ))}
        </select>
      </div>
      <div className="space-y-2">
        <Label htmlFor="assign-reason">{t("admin.detail.reasonLabel")}</Label>
        <Input
          id="assign-reason"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          placeholder={t("admin.detail.reasonPlaceholder")}
        />
      </div>
      {error && (
        <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {t("admin.detail.assignError")}
        </p>
      )}
      {notice && (
        <p className="rounded-md bg-primary/10 px-3 py-2 text-sm text-primary">
          {notice}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={busy || !mentorId}>
          {busy
            ? t("admin.detail.working")
            : currentMentorId
              ? t("admin.detail.reassign")
              : t("admin.detail.assign")}
        </Button>
        {currentMentorId && (
          <Button
            type="button"
            variant="outline"
            disabled={busy}
            onClick={onUnassign}
          >
            {t("admin.detail.unassign")}
          </Button>
        )}
      </div>
    </form>
  );
}

export function AdminUserDetail({ userId }: { userId: string }) {
  const detail = useAdminUser(userId);
  const checkins = useAdminUserCheckins(userId);
  const followUps = useAdminUserFollowUps(userId);

  if (detail.isLoading) return <LoadingCard />;
  if (detail.isError || !detail.data) return <ErrorCard onRetry={() => detail.refetch()} />;

  const { user, goal, roadmap, active_assignment, assignments } = detail.data;

  return (
    <div className="space-y-6">
      <div>
        <Link
          href="/admin"
          className="text-sm text-muted-foreground underline-offset-4 hover:underline"
        >
          {t("admin.detail.back")}
        </Link>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight">
          {user.email}
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {[user.first_name, user.last_name].filter(Boolean).join(" ") ||
            user.role}
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">{t("admin.detail.goalTitle")}</CardTitle>
          </CardHeader>
          <CardContent>
            {goal ? (
              <div className="space-y-1 text-sm">
                <p className="font-medium">{goal.title}</p>
                {goal.description && (
                  <p className="text-muted-foreground">{goal.description}</p>
                )}
                <p className="text-xs text-muted-foreground">
                  {goal.current_level} · {goal.daily_availability_minutes} min/day
                </p>
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">
                {t("admin.detail.noGoal")}
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              {t("admin.detail.roadmapTitle")}
            </CardTitle>
          </CardHeader>
          <CardContent>
            {roadmap ? (
              <div className="space-y-1 text-sm">
                <p className="font-medium">
                  {roadmap.title || t("admin.detail.roadmapTitle")}
                </p>
                {roadmap.summary && (
                  <p className="text-muted-foreground">{roadmap.summary}</p>
                )}
                <p className="text-xs text-muted-foreground">
                  {roadmap.sprint_count} {t("admin.detail.sprints")} ·{" "}
                  {roadmap.done_tasks}/{roadmap.total_tasks}{" "}
                  {t("admin.detail.done")}
                </p>
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">
                {t("admin.detail.noRoadmap")}
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("admin.detail.pacePartnerTitle")}</CardTitle>
          <CardDescription>{t("admin.detail.assignHint")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <AssignForm
            userId={user.id}
            currentMentorId={active_assignment?.mentor ?? null}
          />
          <div>
            <h3 className="text-sm font-medium">
              {t("admin.detail.historyTitle")}
            </h3>
            {assignments.length === 0 ? (
              <p className="mt-2 text-sm text-muted-foreground">
                {t("admin.detail.historyEmpty")}
              </p>
            ) : (
              <ul className="mt-2 divide-y divide-border">
                {assignments.map((a) => (
                  <li
                    key={a.id}
                    className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm"
                  >
                    <div>
                      <span className="font-medium">{a.mentor_email}</span>
                      <span className="ml-2 text-xs text-muted-foreground">
                        {new Date(a.started_at).toLocaleDateString()}
                        {a.ended_at
                          ? ` → ${new Date(a.ended_at).toLocaleDateString()}`
                          : ""}
                      </span>
                      {a.reason && (
                        <p className="text-xs text-muted-foreground">
                          {a.reason}
                        </p>
                      )}
                    </div>
                    <Badge variant={a.is_active ? "default" : "secondary"}>
                      {a.is_active
                        ? t("admin.detail.activeBadge")
                        : t("admin.detail.endedBadge")}
                    </Badge>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            {t("admin.detail.checkinsTitle")}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {checkins.isLoading ? (
            <Skeleton className="h-16 w-full" />
          ) : checkins.isError ? (
            <ErrorStateBody
              message={t("admin.detail.checkinsLoadError")}
              onRetry={() => checkins.refetch()}
              retrying={checkins.isFetching}
            />
          ) : (checkins.data?.results.length ?? 0) === 0 ? (
            <p className="text-sm text-muted-foreground">
              {t("admin.detail.checkinsEmpty")}
            </p>
          ) : (
            <ul className="divide-y divide-border">
              {checkins.data?.results.map((c) => (
                <li key={c.id} className="py-3 first:pt-0 last:pb-0">
                  <p className="text-sm font-medium">{c.report_date}</p>
                  <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">
                    {c.yesterday_accomplishments}
                  </p>
                  <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">
                    {c.today_plan}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            {t("admin.detail.followupsTitle")}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {followUps.isLoading ? (
            <Skeleton className="h-16 w-full" />
          ) : followUps.isError ? (
            <ErrorStateBody
              message={t("admin.detail.followupsLoadError")}
              onRetry={() => followUps.refetch()}
              retrying={followUps.isFetching}
            />
          ) : (followUps.data?.results.length ?? 0) === 0 ? (
            <p className="text-sm text-muted-foreground">
              {t("admin.detail.followupsEmpty")}
            </p>
          ) : (
            <ul className="divide-y divide-border">
              {followUps.data?.results.map((n) => (
                <li key={n.id} className="py-3 first:pt-0 last:pb-0">
                  <p className="whitespace-pre-wrap text-sm">{n.note}</p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {n.author_email} ·{" "}
                    {new Date(n.created_at).toLocaleString()}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
