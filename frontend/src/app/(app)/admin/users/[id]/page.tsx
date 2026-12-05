import { notFound, redirect } from "next/navigation";

import { AdminUserDetail } from "@/components/admin/user-detail";
import { getMeServer } from "@/lib/api-server";
import { homeForRole, ROLES } from "@/lib/constants";


export const instant = false; // dynamic auth-gated route: allows blocking data access under cacheComponents
export default async function AdminUserPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const user = await getMeServer();
  if (!user) redirect("/login");
  if (user.role !== ROLES.ADMIN) redirect(homeForRole(user.role));

  const { id } = await params;
  if (!id) notFound();
  return <AdminUserDetail userId={id} />;
}
