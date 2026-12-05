import { ROUTES, ROLES, type Role } from "@/lib/constants";

export type NavIconName = "dashboard" | "goal" | "roadmap" | "board" | "message" | "users"
  | "dashboard" | "chat"
  | "goal"
  | "roadmap"
  | "board"
  | "message"
  | "users";

export type NavItem = {
  href: string;
  labelKey: string;
  icon: NavIconName;
  roles: Role[];
};

export const NAV_ITEMS: NavItem[] = [
  {
    href: ROUTES.dashboard,
    labelKey: "nav.dashboard",
    icon: "dashboard",
    roles: [ROLES.USER],
  },
  {
    href: ROUTES.goal,
    labelKey: "nav.goal",
    icon: "goal",
    roles: [ROLES.USER],
  },
  {
    href: ROUTES.roadmap,
    labelKey: "nav.roadmap",
    icon: "roadmap",
    roles: [ROLES.USER],
  },
  {
    href: ROUTES.board,
    labelKey: "nav.board",
    icon: "board",
    roles: [ROLES.USER, ROLES.SCRUM_MASTER, ROLES.ADMIN],
  },
  {
    href: ROUTES.chat,
    labelKey: "nav.chat",
    icon: "message",
    roles: [ROLES.USER],
  },
  {
    href: ROUTES.mentor,
    labelKey: "nav.pacePartner",
    icon: "users",
    roles: [ROLES.SCRUM_MASTER],
  },
  {
    href: ROUTES.admin,
    labelKey: "nav.admin",
    icon: "message",
    roles: [ROLES.ADMIN],
  },
  {
    href: ROUTES.settings,
    labelKey: "nav.settings",
    icon: "message",
    roles: [ROLES.USER, ROLES.SCRUM_MASTER, ROLES.ADMIN],
  },
];

export function navForRole(role: Role): NavItem[] {
  return NAV_ITEMS.filter((item) => item.roles.includes(role));
}
