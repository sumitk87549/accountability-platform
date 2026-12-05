import { ApiError, apiFetch } from "@/lib/api";
import type { components } from "@/lib/api-types";

export type Goal = components["schemas"]["Goal"];
export type GoalWriteRequest = components["schemas"]["GoalWriteRequest"];
export type PatchedGoalWriteRequest =
  components["schemas"]["PatchedGoalWriteRequest"];

/** Returns null when the user has no goal yet (404 is a valid state). */
export async function fetchMyGoal(): Promise<Goal | null> {
  try {
    return await apiFetch<Goal>("/api/v1/goals/me/");
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

export function createGoal(body: GoalWriteRequest) {
  return apiFetch<Goal>("/api/v1/goals/", { method: "POST", body });
}

export function updateMyGoal(body: PatchedGoalWriteRequest) {
  return apiFetch<Goal>("/api/v1/goals/me/", { method: "PATCH", body });
}
