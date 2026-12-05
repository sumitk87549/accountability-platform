import { apiFetch } from "@/lib/api";
import type { components } from "@/lib/api-types";

export type AppNotification = components["schemas"]["NotificationRead"];
export type NotificationPreference =
  components["schemas"]["NotificationPreference"];
export type NotificationPreferenceRequest =
  components["schemas"]["NotificationPreferenceRequest"];

export type NotificationListResponse = {
  count: number;
  next: string | null;
  previous: string | null;
  results: AppNotification[];
};

export type UnreadCountResponse = { count: number };

export async function fetchNotifications(): Promise<AppNotification[]> {
  const data = await apiFetch<NotificationListResponse>(
    "/api/v1/notifications/?page_size=20",
  );
  return data.results;
}

export function fetchUnreadCount() {
  return apiFetch<UnreadCountResponse>("/api/v1/notifications/unread-count/");
}

export function markNotificationRead(id: string) {
  return apiFetch<AppNotification>(`/api/v1/notifications/${id}/read/`, {
    method: "POST",
  });
}

export function markAllNotificationsRead() {
  return apiFetch<UnreadCountResponse>("/api/v1/notifications/read-all/", {
    method: "POST",
  });
}

export function fetchNotificationPreferences() {
  return apiFetch<NotificationPreference>(
    "/api/v1/notifications/preferences/",
  );
}

export function updateNotificationPreferences(
  body: NotificationPreferenceRequest,
) {
  return apiFetch<NotificationPreference>(
    "/api/v1/notifications/preferences/",
    { method: "PATCH", body },
  );
}

export function setRemindersPaused(paused: boolean) {
  return apiFetch<NotificationPreference>(
    "/api/v1/notifications/preferences/pause/",
    { method: "POST", body: { paused } },
  );
}
