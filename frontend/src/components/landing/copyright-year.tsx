"use client";

import { useSyncExternalStore } from "react";

import { messages } from "@/lib/i18n/messages/en";

const subscribe = () => () => {};
const getSnapshot = () => true;
const getServerSnapshot = () => false;

export function CopyrightYear() {
  const mounted = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
  return (
    <>
      {mounted ? `© ${new Date().getFullYear()} ${messages.appName}.` : null}{" "}
    </>
  );
}
