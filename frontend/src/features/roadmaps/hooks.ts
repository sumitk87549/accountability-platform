"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type {
  ManualDraftRequest,
  Roadmap,
  RoadmapDraftUpdateRequest,
  RoadmapReviseRequest,
} from "./api";
import {
  approveRoadmap,
  createManualRoadmap,
  discardRoadmap,
  fetchApprovedRoadmap,
  fetchMyRoadmap,
  generateRoadmap,
  reviseRoadmap,
  updateManualRoadmapDraft,
  updateRoadmapDraft,
} from "./api";

const ROADMAP_KEY = ["roadmap", "me"] as const;
const APPROVED_ROADMAP_KEY = ["roadmap", "approved"] as const;

export function useMyRoadmap() {
  return useQuery({
    queryKey: ROADMAP_KEY,
    queryFn: fetchMyRoadmap,
  });
}

export function useApprovedRoadmap() {
  return useQuery({
    queryKey: APPROVED_ROADMAP_KEY,
    queryFn: fetchApprovedRoadmap,
  });
}

export function useGenerateRoadmap() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: generateRoadmap,
    onSuccess: (roadmap) => queryClient.setQueryData(ROADMAP_KEY, roadmap),
  });
}

export function useReviseRoadmap() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: RoadmapReviseRequest) => reviseRoadmap(body),
    onSuccess: (roadmap) => queryClient.setQueryData(ROADMAP_KEY, roadmap),
  });
}

export function useApproveRoadmap() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => approveRoadmap(id),
    onSuccess: (roadmap) => {
      queryClient.setQueryData(ROADMAP_KEY, roadmap);
      queryClient.invalidateQueries({ queryKey: APPROVED_ROADMAP_KEY });
    },
  });
}

export function useDiscardRoadmap() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => discardRoadmap(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ROADMAP_KEY }),
  });
}

export function useUpdateRoadmapDraft() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: RoadmapDraftUpdateRequest) =>
      updateRoadmapDraft(body),
    onSuccess: (roadmap: Roadmap) =>
      queryClient.setQueryData(ROADMAP_KEY, roadmap),
  });
}

export function useCreateManualRoadmap() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createManualRoadmap,
    onSuccess: (roadmap) => {
      queryClient.setQueryData(ROADMAP_KEY, roadmap);
      queryClient.invalidateQueries({ queryKey: APPROVED_ROADMAP_KEY });
    },
  });
}

export function useUpdateManualRoadmapDraft() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: ManualDraftRequest) => updateManualRoadmapDraft(body),
    onSuccess: (roadmap: Roadmap) =>
      queryClient.setQueryData(ROADMAP_KEY, roadmap),
  });
}
