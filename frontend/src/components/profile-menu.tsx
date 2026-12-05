"use client";

import { useRouter } from "next/navigation";

import { useLogout } from "@/features/auth/hooks";
import type { MeResponse } from "@/lib/api-server";
import { t } from "@/lib/i18n/messages/en";
import { roleLabel } from "@/lib/roles";
import { cn, initialsFromEmail } from "@/lib/utils";

import { ThemeToggle } from "./theme-toggle";
import { Button } from "./ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "./ui/dropdown-menu";

export function ProfileMenu({ user }: { user: MeResponse }) {
  const logout = useLogout();
  const router = useRouter();

  const handleLogout = () =>
    logout.mutate(undefined, {
      onSettled: () => {
        router.push("/login");
        router.refresh();
      },
    });

  return (
    <div className="flex items-center gap-1">
      <ThemeToggle />
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            variant="ghost"
            size="icon"
            className="rounded-full"
            aria-label={user.email}
          >
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/15 text-xs font-semibold text-primary">
              {initialsFromEmail(user.email)}
            </span>
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-56">
          <DropdownMenuLabel>
            <div className="flex flex-col">
              <span className="truncate text-sm font-medium">{user.email}</span>
              <span className="text-xs font-normal text-muted-foreground">
                {t("common.role")}: {roleLabel(user.role)}
              </span>
            </div>
          </DropdownMenuLabel>
          <DropdownMenuSeparator />
          <DropdownMenuItem
            className={cn("text-destructive focus:text-destructive")}
            onSelect={handleLogout}
            disabled={logout.isPending}
          >
            {t("auth.logout")}
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </div>
  );
}
