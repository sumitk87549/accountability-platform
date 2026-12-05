"use client";

import Link from "next/link";

import { EmptyState, ErrorState } from "@/components/feedback";
import { PageHeader } from "@/components/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { useAdminUsers } from "@/features/admin/hooks";
import { useAssignedUsers } from "@/features/mentor/hooks";
import { ROUTES } from "@/lib/constants";
import type { Role } from "@/lib/constants";
import { t } from "@/lib/i18n/messages/en";
import { cn } from "@/lib/utils";

type LearnerLink = { id: string; name: string; subtitle: string | null };

function displayName(u: {
  first_name?: string;
  last_name?: string;
  email: string;
}): string {
  const name = [u.first_name, u.last_name].filter(Boolean).join(" ").trim();
  return name || u.email;
}

function PickerShell({
  isLoading,
  isError,
  onRetry,
  learners,
}: {
  isLoading: boolean;
  isError: boolean;
  onRetry: () => void;
  learners: LearnerLink[];
}) {
  return (
    <div className="space-y-6">
      <PageHeader
        title={t("board.title")}
        description={t("board.pickLearnerSubtitle")}
      />

      {isLoading ? (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2" aria-busy="true">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-20 w-full rounded-lg" />
          ))}
        </div>
      ) : isError ? (
        <ErrorState
          message={t("board.loadError")}
          onRetry={onRetry}
        />
      ) : learners.length === 0 ? (
        <EmptyState title={t("board.noLearners")} />
      ) : (
        <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {learners.map((u) => (
            <li key={u.id}>
              <Link
                href={`${ROUTES.board}?learner=${u.id}`}
                className={cn(
                  "block rounded-lg border border-border bg-card p-4 shadow-sm",
                  "transition-shadow hover:shadow-md",
                  "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
                )}
              >
                <p className="font-medium">{u.name}</p>
                <p className="mt-0.5 truncate text-sm text-muted-foreground">
                  {u.subtitle ?? ""}
                </p>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function MentorPicker() {
  const query = useAssignedUsers();
  const learners: LearnerLink[] = (query.data?.results ?? []).map((u) => ({
    id: u.id,
    name: displayName(u),
    subtitle: u.goal_title,
  }));
  return (
    <PickerShell
      isLoading={query.isLoading}
      isError={query.isError}
      onRetry={() => query.refetch()}
      learners={learners}
    />
  );
}

function AdminPicker() {
  const query = useAdminUsers({ role: "USER" });
  const learners: LearnerLink[] = (query.data?.results ?? []).map((u) => ({
    id: u.id,
    name: displayName(u),
    subtitle: u.email,
  }));
  return (
    <PickerShell
      isLoading={query.isLoading}
      isError={query.isError}
      onRetry={() => query.refetch()}
      learners={learners}
    />
  );
}

/** Learner picker shown to scrum masters/admins before opening a board. */
export function LearnerPicker({ role }: { role: Role }) {
  return role === "SCRUM_MASTER" ? <MentorPicker /> : <AdminPicker />;
}
