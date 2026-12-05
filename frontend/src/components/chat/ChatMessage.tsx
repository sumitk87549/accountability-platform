"use client";

import type { ChatMessage } from "@/features/chat/api";
import { t } from "@/lib/i18n/messages/en";
import { cn } from "@/lib/utils";

interface ChatMessageProps {
  message: ChatMessage;
  currentUserId: string;
}

export function ChatMessage({ message, currentUserId }: ChatMessageProps) {
  const isSent = message.sender === currentUserId;
  const senderName = isSent ? t("chat.you") : message.sender_name ?? message.sender_email ?? t("chat.partner");
  const createdAt = new Date(message.created_at).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <div
      className={cn(
        "flex w-full max-w-[80%] mb-2 rounded-lg p-3 text-sm",
        isSent
          ? "mr-auto bg-primary text-primary-foreground"
          : "ml-auto bg-muted text-muted-foreground",
      )}
    >
      {!isSent && (
        <span className="block text-xs font-medium text-muted-foreground mb-1">
          {senderName}
        </span>
      )}
      <p className="leading-relaxed">{message.body}</p>
      <div className="flex items-baseline justify-end gap-1 mt-1">
        <span className="text-[10px] text-muted-foreground">{createdAt}</span>
        {isSent && (
          <span className="text-[10px] font-medium">
            {message.read_at ? t("chat.read") : t("chat.delivered")}
          </span>
        )}
      </div>
    </div>
  );
}