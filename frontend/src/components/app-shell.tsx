import Link from "next/link";
import Image from "next/image";

import type { MeResponse } from "@/lib/api-server";
import { homeForRole } from "@/lib/constants";
import { t } from "@/lib/i18n/messages/en";
import { roleLabel } from "@/lib/roles";
import { initialsFromEmail } from "@/lib/utils";

import { Badge } from "./ui/badge";
import { MobileNav } from "./mobile-nav";
import { navForRole } from "./nav-items";
import { NotificationBell } from "./notifications/notification-bell";
import { ProfileMenu } from "./profile-menu";
import { NavLinks } from "./nav-links";

function BrandMark({ href }: { href: string }) {
  return (
    <Link
      href={href}
      className="flex min-h-[44px] items-center gap-2 rounded-md px-1 text-base font-semibold tracking-tight"
    >
      <Image
        src="/assets/brand/stepwise-icon.svg"
        alt="STEPWISE"
        width={32}
        height={32}
        className="h-8 w-8"
      />
      {t("appName")}
    </Link>
  );
}

export function AppShell({
  user,
  children,
}: {
  user: MeResponse;
  children: React.ReactNode;
}) {
  const items = navForRole(user.role);
  const home = homeForRole(user.role);

  return (
    <div className="flex min-h-dvh">
      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-border bg-card md:flex">
        <div className="flex h-16 items-center px-4">
          <BrandMark href={home} />
        </div>
        <div className="flex-1 overflow-y-auto px-3 py-2">
          <NavLinks items={items} />
        </div>
        <div className="border-t border-border px-4 py-3">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary/15 text-xs font-semibold text-primary">
              {initialsFromEmail(user.email)}
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">{user.email}</p>
              <Badge variant="secondary" className="mt-0.5">
                {roleLabel(user.role)}
              </Badge>
            </div>
          </div>
        </div>
      </aside>

      {/* Mobile top bar */}
      <div className="fixed inset-x-0 top-0 z-40 flex h-14 items-center justify-between border-b border-border bg-card/95 px-2 backdrop-blur supports-[backdrop-filter]:bg-card/80 md:hidden">
        <MobileNav items={items} />
        <BrandMark href={home} />
        <div className="flex items-center gap-1">
          <NotificationBell />
          <ProfileMenu user={user} />
        </div>
      </div>

      {/* Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 hidden h-16 items-center justify-end gap-1 border-b border-border bg-card/95 px-6 backdrop-blur supports-[backdrop-filter]:bg-card/80 md:flex">
          <NotificationBell />
          <ProfileMenu user={user} />
        </header>
        <main className="flex-1 px-4 pb-10 pt-20 md:px-8 md:pt-8">
          <div className="mx-auto w-full max-w-5xl">{children}</div>
        </main>
      </div>
    </div>
  );
}
