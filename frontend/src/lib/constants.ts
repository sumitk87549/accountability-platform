export const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export const ROUTES = {
  home: "/",
  chat: "/chat",
  login: "/login",
  signup: "/signup",
  authCallback: "/auth/callback",
  dashboard: "/dashboard",
  goal: "/goal",
  roadmap: "/roadmap",
  onboarding: "/onboarding",
  board: "/board",
  mentor: "/mentor",
  admin: "/admin",
  settings: "/settings",
} as const;

export const ROLES = {
  USER: "USER",
  SCRUM_MASTER: "SCRUM_MASTER",
  ADMIN: "ADMIN",
} as const;

export type Role = (typeof ROLES)[keyof typeof ROLES];

export function homeForRole(role: Role): string {
  switch (role) {
    case ROLES.SCRUM_MASTER:
      return ROUTES.mentor;
    case ROLES.ADMIN:
      return ROUTES.admin;
    default:
      return ROUTES.dashboard;
  }
}
