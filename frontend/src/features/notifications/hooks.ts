"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { AppNotification, NotificationPreferenceRequest } from "./api";
import {
  fetchNotificationPreferences,
  fetchNotifications,
  fetchUnreadCount,
  markAllNotificationsRead,
  markNotificationRead,
  setRemindersPaused,
  updateNotificationPreferences,
} from "./api";

const LIST_KEY = ["notifications", "list"] as const;
const UNREAD_KEY = ["notifications", "unread-count"] as const;
const PREFS_KEY = ["notifications", "preferences"] as const;

export function useNotifications(enabled = true) {
  return useQuery({
    queryKey: LIST_KEY,
    queryFn: fetchNotifications,
    enabled,
  });
}

export function useUnreadCount() {
  return useQuery({
    queryKey: UNREAD_KEY,
    queryFn: fetchUnreadCount,
    // Lightweight poll so the badge stays fresh without websockets.
    refetchInterval: 60_000,
    refetchIntervalInBackground: false,
  });
}

function useInvalidateNotifications() {
  const queryClient = useQueryClient();
  return () => {
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
  };
}

export function useMarkNotificationRead() {
  const queryClient = useQueryClient();
  const invalidate = useInvalidateNotifications();
  return useMutation({
    mutationFn: (id: string) => markNotificationRead(id),
    // Optimistic: flip is_read locally so the badge drops instantly.
    onMutate: async (id) => {
      await queryClient.cancelQueries({ queryKey: LIST_KEY });
      const previous = queryClient.getQueryData<AppNotification[]>(LIST_KEY);
      queryClient.setQueryData<AppNotification[]>(LIST_KEY, (items) =>
        items?.map((n) =>
          n.id === id ? { ...n, is_read: true, read_at: new Date().toISOString() } : n,
        ),
      );
      return { previous };
    },
    onError: (_err, _id, context) => {
      if (context?.previous) {
        queryClient.setQueryData(LIST_KEY, context.previous);
      }
    },
    onSettled: invalidate,
  });
}

export function useMarkAllNotificationsRead() {
  const queryClient = useQueryClient();
  const invalidate = useInvalidateNotifications();
  return useMutation({
    mutationFn: markAllNotificationsRead,
    onMutate: async () => {
      await queryClient.cancelQueries({ queryKey: LIST_KEY });
      const previous = queryClient.getQueryData<AppNotification[]>(LIST_KEY);
      const now = new Date().toISOString();
      queryClient.setQueryData<AppNotification[]>(LIST_KEY, (items) =>
        items?.map((n) =>
          n.is_read ? n : { ...n, is_read: true, read_at: now },
        ),
      );
      return { previous };
    },
    onError: (_err, _vars, context) => {
      if (context?.previous) {
        queryClient.setQueryData(LIST_KEY, context.previous);
      }
    },
    onSettled: invalidate,
  });
}

export function useNotificationPreferences() {
  return useQuery({
    queryKey: PREFS_KEY,
    queryFn: fetchNotificationPreferences,
  });
}

export function useUpdateNotificationPreferences() {
  const invalidate = useInvalidateNotifications();
  return useMutation({
    mutationFn: (data: NotificationPreferenceRequest) =>
      updateNotificationPreferences(data),
    onSettled: invalidate,
  });
}

export function useSetRemindersPaused() {
  const invalidate = useInvalidateNotifications();
  return useMutation({
    mutationFn: (paused: boolean) => setRemindersPaused(paused),
    onSettled: invalidate,
  });
}
