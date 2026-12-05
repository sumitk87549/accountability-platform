import { redirect } from "next/navigation";
import { getMeServer } from "@/lib/api-server";
import { ROLES } from "@/lib/constants";
import { ChatThread } from "@/components/chat/ChatThread";

export const instant = false; // dynamic auth-gated route: allows blocking data access under cacheComponents

export default async function ChatPage() {
  const user = await getMeServer();
  if (!user) redirect("/login");
  if (user.role !== ROLES.USER && user.role !== ROLES.SCRUM_MASTER)
    redirect("/dashboard");
  return (
    <ChatThread currentUserId={user.id} pacePartner={user.mentor ?? null} />
  );
}