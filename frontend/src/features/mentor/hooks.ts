"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type {
  AccountabilityFilter,
  ActiveTask,
  AssignedUser,
  AssignedUserDetail,
  DashboardSummary,
  FollowUpNote,
  Paged,
} from "./api";
import {
  createFollowUp,
  fetchActiveTasks,
  fetchAssignedUser,
  fetchAssignedUsers,
  fetchDashboardSummary,
  fetchFollowUps,
} from "./api";

const ASSIGNED_KEY = ["mentor", "assigned-users"] as const;
const ACTIVE_TASKS_KEY = ["mentor", "active-tasks"] as const;
const DASHBOARD_KEY = ["mentor", "dashboard"] as const;

export function useDashboardSummary() {
  return useQuery<DashboardSummary>({
    queryKey: DASHBOARD_KEY,
    queryFn: fetchDashboardSummary,
  });
}

export function useAssignedUsers(filter: AccountabilityFilter = "all") {
  return useQuery<Paged<AssignedUser>>({
    queryKey: [...ASSIGNED_KEY, filter],
    queryFn: () => fetchAssignedUsers(filter),
  });
}

export function useAssignedUser(id: string) {
  return useQuery<AssignedUserDetail>({
    queryKey: [...ASSIGNED_KEY, "detail", id],
    queryFn: () => fetchAssignedUser(id),
    enabled: Boolean(id),
  });
}

export function useActiveTasks() {
  return useQuery<Paged<ActiveTask>>({
    queryKey: ACTIVE_TASKS_KEY,
    queryFn: fetchActiveTasks,
  });
}

export function useFollowUps(userId: string) {
  return useQuery<Paged<FollowUpNote>>({
    queryKey: [...ASSIGNED_KEY, "followups", userId],
    queryFn: () => fetchFollowUps(userId),
    enabled: Boolean(userId),
  });
}

export function useCreateFollowUp(userId: string) {
  const queryClient = useQueryClient();
  return useMutation<FollowUpNote, Error, string>({
    mutationFn: (note: string) => createFollowUp(userId, note),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: [...ASSIGNED_KEY, "followups", userId],
      });
    },
  });
}
