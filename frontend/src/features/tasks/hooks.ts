"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type {
  BoardColumnUpdate,
  BoardColumnWrite,
  BoardTask,
  TaskCreateRequest,
  TaskUpdateRequest,
} from "./api";
import {
  createColumn,
  createTask,
  deleteColumn,
  fetchBoardSprints,
  fetchColumns,
  fetchTasks,
  updateColumn,
  updateTask,
} from "./api";

const boardKey = (learnerId?: string) =>
  ["tasks", "board", learnerId ?? "me"] as const;
const sprintsKey = (learnerId?: string) =>
  ["tasks", "sprints", learnerId ?? "me"] as const;
const columnsKey = (learnerId?: string) =>
  ["tasks", "columns", learnerId ?? "me"] as const;

export function useBoardTasks(learnerId?: string) {
  return useQuery({
    queryKey: boardKey(learnerId),
    queryFn: () => fetchTasks(learnerId),
  });
}

export function useBoardSprints(learnerId?: string) {
  return useQuery({
    queryKey: sprintsKey(learnerId),
    queryFn: () => fetchBoardSprints(learnerId),
  });
}

export function useBoardColumns(learnerId?: string) {
  return useQuery({
    queryKey: columnsKey(learnerId),
    queryFn: () => fetchColumns(learnerId),
  });
}

function useInvalidateBoard() {
  const queryClient = useQueryClient();
  return () => {
    queryClient.invalidateQueries({ queryKey: ["tasks", "board"] });
    queryClient.invalidateQueries({ queryKey: ["tasks", "columns"] });
  };
}

export function useCreateTask() {
  const invalidate = useInvalidateBoard();
  return useMutation({
    mutationFn: (data: TaskCreateRequest) => createTask(data),
    onSuccess: invalidate,
  });
}

export function useUpdateTask(learnerId?: string) {
  const queryClient = useQueryClient();
  const key = boardKey(learnerId);
  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: TaskUpdateRequest }) =>
      updateTask(id, data),
    // Optimistic update; rollback + error surfaced on failure.
    onMutate: async ({ id, data }) => {
      await queryClient.cancelQueries({ queryKey: key });
      const previous = queryClient.getQueryData<BoardTask[]>(key);
      const patch = Object.fromEntries(
        Object.entries(data).filter(([, v]) => v !== undefined),
      );
      queryClient.setQueryData<BoardTask[]>(key, (tasks) =>
        tasks?.map((t) => (t.id === id ? { ...t, ...patch } : t)),
      );
      return { previous };
    },
    onError: (_err, _vars, context) => {
      if (context?.previous) {
        queryClient.setQueryData(key, context.previous);
      }
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: key });
      // Column membership changes task_count on the columns list.
      queryClient.invalidateQueries({ queryKey: ["tasks", "columns"] });
    },
  });
}

export function useCreateColumn(learnerId?: string) {
  const invalidate = useInvalidateBoard();
  return useMutation({
    mutationFn: (data: BoardColumnWrite) => createColumn(learnerId, data),
    onSuccess: invalidate,
  });
}

export function useUpdateColumn() {
  const invalidate = useInvalidateBoard();
  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: BoardColumnUpdate }) =>
      updateColumn(id, data),
    onSuccess: invalidate,
  });
}

export function useDeleteColumn() {
  const invalidate = useInvalidateBoard();
  return useMutation({
    mutationFn: (id: string) => deleteColumn(id),
    onSuccess: invalidate,
  });
}
