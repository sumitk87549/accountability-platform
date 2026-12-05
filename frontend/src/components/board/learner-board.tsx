"use client";

import { Skeleton } from "@/components/ui/skeleton";
import { TaskBoard } from "@/components/board/task-board";
import { LearnerPicker } from "@/components/board/learner-picker";
import { useAdminUser } from "@/features/admin/hooks";
import { useAssignedUser } from "@/features/mentor/hooks";
import type { Role } from "@/lib/constants";

function displayName(u: {
  first_name?: string;
  last_name?: string;
  email: string;
}): string {
  const name = [u.first_name, u.last_name].filter(Boolean).join(" ").trim();
  return name || u.email;
}

function MentorNamedBoard({ learnerId }: { learnerId: string }) {
  const detail = useAssignedUser(learnerId);
  const name = detail.data ? displayName(detail.data.user) : undefined;
  if (detail.isLoading) {
    return (
      <div className="space-y-6" aria-busy="true">
        <Skeleton className="h-10 w-56" />
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          {[0, 1, 2].map((c) => (
            <Skeleton key={c} className="h-64 w-full rounded-xl" />
          ))}
        </div>
      </div>
    );
  }
  return <TaskBoard learnerId={learnerId} learnerName={name} />;
}

function AdminNamedBoard({ learnerId }: { learnerId: string }) {
  const detail = useAdminUser(learnerId);
  const name = detail.data ? displayName(detail.data.user) : undefined;
  if (detail.isLoading) {
    return (
      <div className="space-y-6" aria-busy="true">
        <Skeleton className="h-10 w-56" />
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          {[0, 1, 2].map((c) => (
            <Skeleton key={c} className="h-64 w-full rounded-xl" />
          ))}
        </div>
      </div>
    );
  }
  return <TaskBoard learnerId={learnerId} learnerName={name} />;
}

/** Role-aware board entry: learners see their own; mentors/admins pick a learner. */
export function LearnerBoard({
  role,
  learnerId,
}: {
  role: Role;
  learnerId?: string;
}) {
  if (role === "USER") return <TaskBoard />;
  if (!learnerId) return <LearnerPicker role={role} />;
  return role === "SCRUM_MASTER" ? (
    <MentorNamedBoard learnerId={learnerId} />
  ) : (
    <AdminNamedBoard learnerId={learnerId} />
  );
}
