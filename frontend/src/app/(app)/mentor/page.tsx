import { redirect } from "next/navigation";

import { MentorDashboard } from "@/components/mentor/mentor-dashboard";
import { getMeServer } from "@/lib/api-server";
import { homeForRole, ROLES } from "@/lib/constants";


export const instant = false; // dynamic auth-gated route: allows blocking data access under cacheComponents
export default async function MentorPage() {
  const user = await getMeServer();
  if (!user) redirect("/login");
  if (user.role !== ROLES.SCRUM_MASTER) redirect(homeForRole(user.role));

  return <MentorDashboard />;
}
