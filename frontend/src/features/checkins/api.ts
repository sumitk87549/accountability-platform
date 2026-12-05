import { apiFetch } from "@/lib/api";
import type { components } from "@/lib/api-types";

export type CheckIn = components["schemas"]["CheckInRead"];
export type CheckInWrite = components["schemas"]["CheckInWriteRequest"];
export type CheckInToday = components["schemas"]["CheckInToday"];

export type CheckInListResponse = {
  count: number;
  next: string | null;
  previous: string | null;
  results: CheckIn[];
};

export async function fetchCheckins(): Promise<CheckIn[]> {
  const data = await apiFetch<CheckInListResponse>(
    "/api/v1/checkins/?page_size=100",
  );
  return data.results;
}

export async function fetchTodayCheckin(): Promise<CheckIn | null> {
  const data = await apiFetch<CheckInToday>("/api/v1/checkins/today/");
  return data.checkin;
}

export function createCheckin(body: CheckInWrite) {
  return apiFetch<CheckIn>("/api/v1/checkins/", {
    method: "POST",
    body,
  });
}

export function updateCheckin(id: string, body: Partial<CheckInWrite>) {
  return apiFetch<CheckIn>(`/api/v1/checkins/${id}/`, {
    method: "PATCH",
    body,
  });
}
