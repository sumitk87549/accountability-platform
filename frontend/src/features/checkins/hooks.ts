"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { CheckInWrite } from "./api";
import { createCheckin, fetchCheckins, fetchTodayCheckin, updateCheckin } from "./api";

const CHECKINS_KEY = ["checkins"] as const;
const TODAY_KEY = ["checkins", "today"] as const;

export function useCheckins() {
  return useQuery({ queryKey: CHECKINS_KEY, queryFn: fetchCheckins });
}

export function useTodayCheckin() {
  return useQuery({ queryKey: TODAY_KEY, queryFn: fetchTodayCheckin });
}

export function useSubmitCheckin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id?: string; data: CheckInWrite | Partial<CheckInWrite> }) =>
      id ? updateCheckin(id, data) : createCheckin(data as CheckInWrite),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: CHECKINS_KEY });
      queryClient.invalidateQueries({ queryKey: TODAY_KEY });
    },
  });
}
