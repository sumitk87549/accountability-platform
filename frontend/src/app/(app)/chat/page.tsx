"use client";
import { redirect } from "next/navigation";
import { getMeServer } from "@/lib/api-server";
import { ROUTES, ROLES } from "@/lib/constants";
import { t } from "@/lib/i18n/messages/en";
import { useConversations, useMessages, useSendMessage, useMarkConversationRead, useUnreadCount } from "@/features/chat/hooks";
import { ChatMessage } from "@/features/chat/api";
import { useState, useEffect } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";


export default async function ChatPage() {
  const user = await getMeServer();
  if (!user) redirect("/login");
  if (user.role !== "USER") redirect("/dashboard");
  return <div>Chat placeholder</div>;
}