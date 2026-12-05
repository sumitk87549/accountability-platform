import { cookies } from "next/headers";
import { cache } from "react";

import { API_URL } from "./constants";

export type MeResponse = {
  id: string;
  email: string;
  role: "USER" | "SCRUM_MASTER" | "ADMIN";
  timezone: string;
  date_joined: string;
  mentor: {
    id: string;
    name: string;
    email: string;
    /** Format: date-time */
    assigned_at: string;
  } | null;
};

/**
 * Server-side fetch of the current user. Forwards the session cookie to the
 * Django API. Returns null when unauthenticated or unreachable.
 * Wrapped in React cache() so layout + page share one request.
 */
export const getMeServer = cache(async (): Promise<MeResponse | null> => {
  const cookieStore = await cookies();
  const cookieHeader = cookieStore.toString();
  if (!cookieHeader) return null;

  try {
    const res = await fetch(`${API_URL}/api/v1/auth/me/`, {
      headers: { cookie: cookieHeader },
      cache: "no-store",
    });
    if (!res.ok) return null;
    return (await res.json()) as MeResponse;
  } catch {
    return null;
  }
});
