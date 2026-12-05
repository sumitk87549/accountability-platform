import { ApiError, apiFetch } from "@/lib/api";
import type { components } from "@/lib/api-types";

export type Roadmap = components["schemas"]["Roadmap"];
export type RoadmapDraft = components["schemas"]["RoadmapDraft"];
export type RoadmapDraftRequest =
  components["schemas"]["RoadmapDraftRequest"];
export type RoadmapDraftUpdateRequest =
  components["schemas"]["PatchedRoadmapDraftUpdateRequest"];
export type SprintRead = components["schemas"]["SprintRead"];
export type RoadmapTaskRead = components["schemas"]["RoadmapTaskRead"];
export type RoadmapDraftSprint =
  components["schemas"]["RoadmapDraftSprint"];
export type RoadmapDraftTask = components["schemas"]["RoadmapDraftTask"];
export type RoadmapReviseRequest =
  components["schemas"]["RoadmapReviseRequest"];
export type ManualDraftRequest = components["schemas"]["ManualDraftRequest"];

/** Returns null when the user has no roadmap yet (404 is a valid state). */
export async function fetchMyRoadmap(): Promise<Roadmap | null> {
  try {
    return await apiFetch<Roadmap>("/api/v1/roadmaps/me/");
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

/** The APPROVED roadmap only — ignores any pending DRAFT (404 → null). */
export async function fetchApprovedRoadmap(): Promise<Roadmap | null> {
  try {
    return await apiFetch<Roadmap>("/api/v1/roadmaps/me/?status=approved");
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

export function generateRoadmap() {
  return apiFetch<Roadmap>("/api/v1/roadmaps/generate/", { method: "POST" });
}

export function reviseRoadmap(body: RoadmapReviseRequest) {
  return apiFetch<Roadmap>("/api/v1/roadmaps/revise/", {
    method: "POST",
    body,
  });
}

export function approveRoadmap(id: string) {
  return apiFetch<Roadmap>(`/api/v1/roadmaps/${id}/approve/`, {
    method: "POST",
  });
}

export function discardRoadmap(id: string) {
  return apiFetch<void>(`/api/v1/roadmaps/${id}/discard/`, {
    method: "POST",
  });
}

export function updateRoadmapDraft(body: RoadmapDraftUpdateRequest) {
  return apiFetch<Roadmap>("/api/v1/roadmaps/me/", {
    method: "PATCH",
    body,
  });
}

/** Create an empty manual DRAFT roadmap (409 → a draft already exists). */
export function createManualRoadmap() {
  return apiFetch<Roadmap>("/api/v1/roadmaps/manual/", { method: "POST" });
}

/** Replace the caller's draft content from the manual builder. */
export function updateManualRoadmapDraft(body: ManualDraftRequest) {
  return apiFetch<Roadmap>("/api/v1/roadmaps/manual/", {
    method: "PUT",
    body,
  });
}
