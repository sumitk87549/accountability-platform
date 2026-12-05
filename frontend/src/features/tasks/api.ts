import { apiFetch } from "@/lib/api";
import type { components } from "@/lib/api-types";

export type BoardTask = components["schemas"]["TaskRead"];
export type BoardSprint = components["schemas"]["SprintOption"];
export type BoardColumn = components["schemas"]["BoardColumn"];
export type BoardColumnColor = components["schemas"]["ColorEnum"];
export type BoardColumnWrite =
  components["schemas"]["BoardColumnWriteRequest"];
export type BoardColumnUpdate =
  components["schemas"]["PatchedBoardColumnUpdateRequest"];
export type TaskStatus = components["schemas"]["StatusAc4Enum"];
export type TaskUpdateRequest =
  components["schemas"]["PatchedTaskUpdateRequest"];
export type TaskCreateRequest = components["schemas"]["TaskCreateRequest"];

export type TaskListResponse = {
  count: number;
  next: string | null;
  previous: string | null;
  results: BoardTask[];
};

function learnerQuery(learnerId?: string): string {
  return learnerId ? `?user=${learnerId}` : "";
}

export async function fetchTasks(learnerId?: string): Promise<BoardTask[]> {
  const params = new URLSearchParams({ page_size: "100" });
  if (learnerId) params.set("user", learnerId);
  const data = await apiFetch<TaskListResponse>(`/api/v1/tasks/?${params}`);
  return data.results;
}

/** Sprints on the visible APPROVED roadmap — includes empty weeks. */
export async function fetchBoardSprints(
  learnerId?: string,
): Promise<BoardSprint[]> {
  const qs = learnerId ? `?user=${learnerId}` : "";
  return apiFetch<BoardSprint[]>(`/api/v1/tasks/sprints/${qs}`);
}

/** Ordered board columns; the backend provisions defaults on first read. */
export async function fetchColumns(
  learnerId?: string,
): Promise<BoardColumn[]> {
  return apiFetch<BoardColumn[]>(
    `/api/v1/board-columns/${learnerQuery(learnerId)}`,
  );
}

export function createColumn(
  learnerId: string | undefined,
  body: BoardColumnWrite,
) {
  return apiFetch<BoardColumn>(
    `/api/v1/board-columns/${learnerQuery(learnerId)}`,
    { method: "POST", body },
  );
}

export function updateColumn(id: string, body: BoardColumnUpdate) {
  return apiFetch<BoardColumn>(`/api/v1/board-columns/${id}/`, {
    method: "PATCH",
    body,
  });
}

export function deleteColumn(id: string) {
  return apiFetch<void>(`/api/v1/board-columns/${id}/`, {
    method: "DELETE",
  });
}

export function createTask(body: TaskCreateRequest) {
  return apiFetch<BoardTask>("/api/v1/tasks/", {
    method: "POST",
    body,
  });
}

export function updateTask(id: string, body: TaskUpdateRequest) {
  return apiFetch<BoardTask>(`/api/v1/tasks/${id}/`, {
    method: "PATCH",
    body,
  });
}
