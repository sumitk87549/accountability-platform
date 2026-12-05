import { apiFetch } from "@/lib/api";
import type { components } from "@/lib/api-types";

export type AdminUser = components["schemas"]["AdminUser"];
export type AdminUserDetail = components["schemas"]["AdminUserDetail"];
export type AdminMentor = components["schemas"]["AdminMentor"];
export type MentorAssignment =
  components["schemas"]["MentorAssignmentRead"];
export type MentorCreateRequest =
  components["schemas"]["MentorCreateRequest"];
export type MentorCreated = components["schemas"]["MentorCreated"];
export type AssignmentCreateRequest =
  components["schemas"]["AssignmentCreateRequest"];
export type CheckIn = components["schemas"]["CheckInRead"];
export type FollowUpNote = components["schemas"]["FollowUpNoteRead"];

export type Paged<T> = {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
};

export function fetchAdminUsers(params?: {
  role?: string;
  mentor?: string;
}): Promise<Paged<AdminUser>> {
  const search = new URLSearchParams({ page_size: "100" });
  if (params?.role) search.set("role", params.role);
  if (params?.mentor) search.set("mentor", params.mentor);
  return apiFetch<Paged<AdminUser>>(`/api/v1/admin/users/?${search}`);
}

export function fetchAdminUser(id: string): Promise<AdminUserDetail> {
  return apiFetch<AdminUserDetail>(`/api/v1/admin/users/${id}/`);
}

export function fetchAdminUserCheckins(id: string): Promise<Paged<CheckIn>> {
  return apiFetch<Paged<CheckIn>>(
    `/api/v1/admin/users/${id}/checkins/?page_size=50`,
  );
}

export function fetchAdminFollowUps(id: string): Promise<Paged<FollowUpNote>> {
  return apiFetch<Paged<FollowUpNote>>(
    `/api/v1/admin/followups/?user=${id}&page_size=50`,
  );
}

export function fetchAdminMentors(): Promise<Paged<AdminMentor>> {
  return apiFetch<Paged<AdminMentor>>("/api/v1/admin/mentors/?page_size=100");
}

export function createMentor(body: MentorCreateRequest) {
  return apiFetch<MentorCreated>("/api/v1/admin/mentors/", {
    method: "POST",
    body,
  });
}

export function assignMentor(body: AssignmentCreateRequest) {
  return apiFetch<MentorAssignment>("/api/v1/admin/assignments/create/", {
    method: "POST",
    body,
  });
}

export function endAssignment(userId: string) {
  return apiFetch<{ ended: boolean }>("/api/v1/admin/assignments/end/", {
    method: "POST",
    body: { user: userId },
  });
}
