import { apiFetch } from "@/lib/api";
import type { components } from "@/lib/api-types";

export type AssignedUser = components["schemas"]["AccountabilityLearner"];
export type AssignedUserDetail =
  components["schemas"]["AssignedUserDetail"];
export type ActiveTask = components["schemas"]["MentorTaskRead"];
export type DashboardSummary =
  components["schemas"]["MentorDashboardSummary"];
export type FollowUpNote = components["schemas"]["FollowUpNoteRead"];

export type AccountabilityFilter =
  | "all"
  | "reported"
  | "pending"
  | "blockers"
  | "attention";

export type Paged<T> = {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
};

export function fetchDashboardSummary(): Promise<DashboardSummary> {
  return apiFetch<DashboardSummary>("/api/v1/mentor/dashboard/");
}

export function fetchAssignedUsers(
  filter: AccountabilityFilter = "all",
): Promise<Paged<AssignedUser>> {
  return apiFetch<Paged<AssignedUser>>(
    `/api/v1/mentor/assigned-users/?page_size=100&filter=${filter}`,
  );
}

export function fetchAssignedUser(id: string): Promise<AssignedUserDetail> {
  return apiFetch<AssignedUserDetail>(`/api/v1/mentor/users/${id}/`);
}

export function fetchActiveTasks(): Promise<Paged<ActiveTask>> {
  return apiFetch<Paged<ActiveTask>>(
    "/api/v1/mentor/active-tasks/?page_size=100",
  );
}

export function fetchFollowUps(userId: string): Promise<Paged<FollowUpNote>> {
  return apiFetch<Paged<FollowUpNote>>(
    `/api/v1/mentor/users/${userId}/followups/?page_size=50`,
  );
}

export function createFollowUp(userId: string, note: string) {
  return apiFetch<FollowUpNote>(
    `/api/v1/mentor/users/${userId}/followups/`,
    { method: "POST", body: { note } },
  );
}
