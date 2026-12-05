"use client";

import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  useConversations,
  useMessages,
  useSendMessage,
  useMarkConversationRead,
  useUnreadCount,
} from "@/features/chat/hooks";
import type { ChatMessage, ChatConversation } from "@/features/chat/api";
import { sendMessage as sendMessageApi } from "@/features/chat/api";
import { ChatMessage as ChatMessageBubble } from "./ChatMessage";
import { EmptyState } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { t } from "@/lib/i18n/messages/en";
import { MessageCircle, Send } from "lucide-react";
import { cn } from "@/lib/utils";

interface ChatThreadProps {
  initialConversationId?: string;
  currentUserId: string;
  pacePartner: { id: string; name: string; email: string; assigned_at: string } | null;
}

export function ChatThread({
  initialConversationId,
  currentUserId,
  pacePartner,
}: ChatThreadProps) {
  const { data: conversations, isLoading: convsLoading, error: convsError } =
    useConversations();
  const unread = useUnreadCount();
  const [conversationId] = useState<string | null>(initialConversationId ?? null);
  const [selectedConversation] = useState<ChatConversation | null>(null);
  const activeConversation =
    (conversations ?? []).find((c: ChatConversation) => c.ended_at === null) ??
    null;
  const resolvedConversationId = initialConversationId ?? conversationId ?? activeConversation?.id ?? null;
  const resolvedSelectedConversation =
    selectedConversation ??
    (initialConversationId
      ? (conversations ?? []).find((c: ChatConversation) => c.id === initialConversationId) ?? null
      : activeConversation);
  const { data: messagesData, isLoading: messagesLoading, error: messagesError } = useMessages(resolvedConversationId ?? "", resolvedConversationId !== null);
  const sendMutation = useSendMessage();
  const markReadMutation = useMarkConversationRead();
  const queryClient = useQueryClient();
  const [inputValue, setInputValue] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!resolvedConversationId) return;
    markReadMutation.mutate(resolvedConversationId);
  }, [resolvedConversationId, markReadMutation]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resolvedConversationId || !inputValue.trim() || sendMutation.isPending)
      return;
    setError(null);
    setSending(true);
    try {
      await sendMessageApi(resolvedConversationId, inputValue.trim());
      setInputValue("");
      setSending(false);
    } catch {
      setError(t("chat.errorSend"));
      setSending(false);
    }
  };

  const messages: ChatMessage[] = (messagesData?.results ?? []).slice().reverse();
  const partnerName =
    pacePartner?.name ??
    resolvedSelectedConversation?.pace_partner_name ??
    resolvedSelectedConversation?.pace_partner_email ??
    resolvedSelectedConversation?.learner_name ??
    resolvedSelectedConversation?.learner_email ??
    t("chat.partner");
  const hasNoConversation =
    !conversations ||
    conversations.length === 0 ||
    !(conversations as ChatConversation[]).some(
      (c: ChatConversation) => c.ended_at === null,
    );
  const hasActiveAssignment = pacePartner !== null;
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };
  useEffect(() => {
    scrollToBottom();
  }, [messages, resolvedConversationId]);

  if (convsError || messagesError) {
    return (
      <div className="flex h-full flex-col items-center justify-center p-6 text-center">
        <p className="text-sm text-muted-foreground">{t("common.error")}</p>
        <Button variant="outline" size="sm" onClick={() => window.location.reload()}>
          {t("common.retry")}
        </Button>
      </div>
    );
  }
  if (convsLoading || messagesLoading) {
    return (
      <div className="flex h-full flex-col items-center justify-center p-6 text-center">
        <p>{t("common.loading")}</p>
      </div>
    );
  }
  if (!hasActiveAssignment) {
    return (
      <div className="flex h-full flex-col items-center justify-center p-6 text-center">
        <EmptyState
          title={t("chat.noPacePartner")}
          body={t("chat.noPacePartnerBody")}
          icon={MessageCircle}
        />
      </div>
    );
  }
  if (hasActiveAssignment && hasNoConversation) {
    return (
      <div className="flex h-full flex-col items-center justify-center p-6 text-center">
        <EmptyState
          title={t("chat.initializing")}
          body={t("chat.initializingBody")}
          icon={MessageCircle}
        />
      </div>
    );
  }

  return (
    <div className="flex h-full flex-col border-l border-border">
      <div className="flex h-16 shrink-0 items-center gap-4 border-b border-border bg-card/50 px-6">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary/15 text-primary">
          <MessageCircle className="h-5 w-5" />
        </div>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium">{partnerName}</p>
          <p className="truncate text-xs text-muted-foreground">{t("chat.partner")}</p>
        </div>
        <div className="ml-auto flex items-center gap-2 text-xs">
          <span
            className={cn(
              "flex h-2 w-2 items-center rounded-full",
              unread.data ?? 0 > 0 ? "bg-destructive" : "bg-success",
            )}
            aria-hidden="true"
          />
          <span className="text-muted-foreground">
            {unread.data ?? 0 > 0
              ? `${unread.data ?? 0} ${t("chat.unread")}`
              : t("chat.read")}
          </span>
        </div>
      </div>
      <div className="flex-1 overflow-y-auto p-4 sm:p-6">
        {messagesLoading && !messages.length && (
          <div className="flex flex-col items-center justify-center h-full text-muted-foreground">
            <p>{t("common.loading")}</p>
          </div>
        )}
        {messagesError && (
          <div className="flex flex-col items-center justify-center h-full">
            <p className="text-sm text-muted-foreground">{t("chat.errorLoad")}</p>
            <Button
              variant="outline"
              size="sm"
              onClick={() =>
                queryClient.invalidateQueries({
                  queryKey: ["chat", "messages", resolvedConversationId],
                })
              }
            >
              {t("common.retry")}
            </Button>
          </div>
        )}
        {!messagesLoading && !messagesError && messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-muted-foreground">
            <p>{t("chat.emptyTitle")}</p>
          </div>
        )}
        {!messagesLoading && !messagesError && messages.length > 0 && (
          <div className="flex flex-col gap-2">
            {messages.map((m) => (
              <ChatMessageBubble key={m.id} message={m} currentUserId={currentUserId} />
            ))}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>
      <form onSubmit={handleSend} className="shrink-0 border-t border-border bg-card p-4 sm:p-6">
        <div className="flex w-full items-center gap-2">
          <Input
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            placeholder={t("chat.messagePlaceholder")}
            disabled={sending || !resolvedConversationId}
            className="flex-1"
          />
          <Button type="submit" disabled={sending || !inputValue.trim() || !resolvedConversationId} className="shrink-0">
            {sending ? t("common.loading") : t("chat.sendButton")}
            {sending ? null : <Send className="ml-1 h-4 w-4" />}
          </Button>
        </div>
        {error && <p className="mt-2 text-xs text-destructive">{error}</p>}
      </form>
    </div>
  );
}
