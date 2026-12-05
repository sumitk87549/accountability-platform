import { redirect } from "next/navigation";

import { AdminDashboard } from "@/components/admin/admin-dashboard";
import { getMeServer } from "@/lib/api-server";
import { homeForRole, ROLES } from "@/lib/constants";


export const instant = false; // dynamic auth-gated route: allows blocking data access under cacheComponents
export default async function AdminPage() {
  const user = await getMeServer();
  if (!user) redirect("/login");
  if (user.role !== ROLES.ADMIN) redirect(homeForRole(user.role));

  return <AdminDashboard />;
}
