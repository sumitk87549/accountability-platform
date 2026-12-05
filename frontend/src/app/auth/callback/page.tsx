"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef } from "react";

import { fetchMe } from "@/features/auth/api";
import { homeForRole } from "@/lib/constants";
import { t } from "@/lib/i18n/messages/en";

export default function AuthCallbackPage() {
  const router = useRouter();
  const ran = useRef(false);

  useEffect(() => {
    if (ran.current) return;
    ran.current = true;
    fetchMe()
      .then((user) => router.replace(homeForRole(user.role)))
      .catch(() => router.replace("/login"));
  }, [router]);

  return (
    <main className="flex flex-1 items-center justify-center">
      <p className="text-sm text-muted-foreground">{t("common.loading")}</p>
    </main>
  );
}
