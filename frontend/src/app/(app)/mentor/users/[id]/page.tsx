import { notFound, redirect } from "next/navigation";

import { MentorUserDetail } from "@/components/mentor/user-detail";
import { getMeServer } from "@/lib/api-server";
import { homeForRole, ROLES } from "@/lib/constants";


export const instant = false; // dynamic auth-gated route: allows blocking data access under cacheComponents
export default async function MentorUserPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const user = await getMeServer();
  if (!user) redirect("/login");
  if (user.role !== ROLES.SCRUM_MASTER) redirect(homeForRole(user.role));

  const { id } = await params;
  if (!id) notFound();
  return <MentorUserDetail userId={id} />;
}
