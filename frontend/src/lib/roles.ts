import { t } from "@/lib/i18n/messages/en";
import type { Role } from "@/lib/constants";

const ROLE_LABEL_KEYS: Record<Role, string> = {
  USER: "roles.user",
  SCRUM_MASTER: "roles.pacePartner",
  ADMIN: "roles.admin",
};

export function roleLabel(role: Role | string): string {
  const key = ROLE_LABEL_KEYS[role as Role];
  return key ? t(key) : role;
}
