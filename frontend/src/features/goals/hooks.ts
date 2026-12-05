"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { Goal, GoalWriteRequest } from "./api";
import { createGoal, fetchMyGoal, updateMyGoal } from "./api";

export function useMyGoal() {
  return useQuery({
    queryKey: ["goal", "me"],
    queryFn: fetchMyGoal,
  });
}

/** Creates the goal when none exists, otherwise updates it. */
export function useSaveGoal() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      goal,
      data,
    }: {
      goal: Goal | null;
      data: GoalWriteRequest;
    }) => (goal ? updateMyGoal(data) : createGoal(data)),
    onSuccess: (goal) => queryClient.setQueryData(["goal", "me"], goal),
  });
}
