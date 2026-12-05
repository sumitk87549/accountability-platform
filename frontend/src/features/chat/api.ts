import { apiFetch } from "@/lib/api";
import type { components } from "@/lib/api-types";

export interface ChatConversation {
  id: string;
  user: string;
  pace_partner: string;
  started_at: string;
  ended_at: string | null;
  user_last_read_at: string | null;
  pace_partner_last_read_at: string | null;
  learner_email: string;
  pace_partner_email: string;
  learner_name: string;
  pace_partner_name: string;
  title: string;
  message: string;
  link: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: string;
  conversation: string;
  sender: string;
  sender_email: string;
  sender_name: string;
  body: string;
  created_at: string;
  read_at: string | null;
}

export interface ChatUnreadCount {
  count: number;
}

export async function fetchConversations(): Promise<ChatConversation[]> {
  const data = await apiFetch<{ results: ChatConversation[] }>(
    "/api/v1/chat/conversations/",
  );
  return data.results;
}

export async function fetchMessages(
  conversationId: string,
  pageSize = 20,
): Promise<{ results: ChatMessage[]; next: string | null; previous: string | null }> {
  const data = await apiFetch<{
    results: ChatMessage[];
    next: string | null;
    previous: string | null;
  }>(`/api/v1/chat/conversations/${conversationId}/messages/?page_size=${pageSize}`);
  return data;
}

export async function sendMessage(
  conversationId: string,
  body: string,
): Promise<ChatMessage> {
  return apiFetch<ChatMessage>(
    `/api/v1/chat/conversations/${conversationId}/messages/`,
    {
      method: "POST",
      body: { body },
    },
  );
}

export async function markConversationRead(
  conversationId: string,
): Promise<ChatConversation> {
  return apiFetch<ChatConversation>(
    `/api/v1/chat/conversations/${conversationId}/read/`,
    { method: "POST" },
  );
}

export async function fetchUnreadCount(): Promise<number> {
  const data = await apiFetch<ChatUnreadCount>("/api/v1/chat/unread-count/");
  return data.count;
}
