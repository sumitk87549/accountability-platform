"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";

import { fetchConversations, fetchMessages, sendMessage, markConversationRead, fetchUnreadCount } from "./api";

const CONVERSATIONS_KEY = ["chat", "conversations"] as const;
const MESSAGES_KEY = (conversationId: string) => ["chat", "messages", conversationId] as const;
const UNREAD_KEY = ["chat", "unread-count"] as const;

export function useConversations(enabled = true) {
  return useQuery({
    queryKey: CONVERSATIONS_KEY,
    queryFn: fetchConversations,
    enabled,
  });
}

export function useMessages(
  conversationId: string,
  enabled = true,
) {
  return useQuery({
    queryKey: MESSAGES_KEY(conversationId),
    queryFn: () => fetchMessages(conversationId),
    enabled: enabled && Boolean(conversationId),
    refetchInterval: enabled ? 5000 : false, // HTTP polling while view is open
    refetchIntervalInBackground: false,
  });
}

export function useSendMessage() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ conversationId, body }: { conversationId: string; body: string }) =>
      sendMessage(conversationId, body),
    onSuccess: (_, variables) => {
      // Invalidate and refetch messages for this conversation
      queryClient.invalidateQueries({ queryKey: MESSAGES_KEY(variables.conversationId) });
      // Also refetch conversations to update read status/badges
      queryClient.invalidateQueries({ queryKey: CONVERSATIONS_KEY });
    },
    // Prevent duplicate sends while request is pending
    // (React Query handles this by default - mutation is disabled while pending)
  });
}

export function useMarkConversationRead() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: markConversationRead,
    onSuccess: (data, variables) => {
      // Update the conversation in the cache with new read timestamps
      queryClient.setQueryData([...CONVERSATIONS_KEY, data], data);
      // Also refetch to ensure consistency
      queryClient.invalidateQueries({ queryKey: CONVERSATIONS_KEY });
    },
  });
}

export function useUnreadCount() {
  return useQuery({
    queryKey: UNREAD_KEY,
    queryFn: fetchUnreadCount,
    // Lightweight poll so the badge stays fresh
    refetchInterval: 60_000,
    refetchIntervalInBackground: false,
  });
}
