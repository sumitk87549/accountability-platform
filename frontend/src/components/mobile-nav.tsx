"use client";

import { Menu } from "lucide-react";
import { useState } from "react";

import type { NavItem } from "./nav-items";
import { NavLinks } from "./nav-links";
import { Button } from "./ui/button";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "./ui/sheet";
import { t } from "@/lib/i18n/messages/en";

export function MobileNav({ items }: { items: NavItem[] }) {
  const [open, setOpen] = useState(false);

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <Button variant="ghost" size="icon" aria-label={t("common.openMenu")}>
          <Menu className="h-5 w-5" />
        </Button>
      </SheetTrigger>
      <SheetContent closeLabel={t("common.close")}>
        <SheetTitle className="sr-only">{t("appName")}</SheetTitle>
        <div className="px-3 pt-14">
          <NavLinks items={items} onNavigate={() => setOpen(false)} />
        </div>
      </SheetContent>
    </Sheet>
  );
}
