"use client";

import Link from "next/link";
import Image from "next/image";
import { useState } from "react";
import { Menu, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ThemeToggle } from "@/components/theme-toggle";
import { messages } from "@/lib/i18n/messages/en";
import { cn } from "@/lib/utils";

const landing = messages.landing;

const navLinks = [
  { href: "/features", label: landing.nav.features },
  { href: "/how-it-works", label: landing.nav.howItWorks },
];

function BrandMark() {
  return (
    <Link
      href="/"
      className="flex items-center gap-2 rounded-md text-base font-semibold tracking-tight"
    >
      <Image
        src="/assets/brand/stepwise-icon.svg"
        alt="STEPWISE"
        width={32}
        height={32}
        className="h-8 w-8"
      />
      {messages.appName}
    </Link>
  );
}

export function PublicHeader() {
  const [open, setOpen] = useState(false);

  return (
    <header className="sticky top-0 z-50 border-b border-border/60 bg-background/80 backdrop-blur">
      <nav
        className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6"
        aria-label="Main"
      >
        <BrandMark />

        <div className="hidden items-center gap-1 md:flex">
          {navLinks.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              className="rounded-md px-3 py-2 text-sm font-medium text-muted-foreground transition-colors duration-150 hover:bg-muted hover:text-foreground"
            >
              {link.label}
            </Link>
          ))}
          <ThemeToggle />
          <Button variant="ghost" size="sm" asChild className="ml-1">
            <Link href="/login">{landing.nav.signIn}</Link>
          </Button>
          <Button size="sm" asChild className="ml-1">
            <Link href="/signup">{landing.nav.getStarted}</Link>
          </Button>
        </div>

        <div className="flex items-center gap-1 md:hidden">
          <ThemeToggle />
          <Button
            variant="ghost"
            size="icon"
            aria-expanded={open}
            aria-controls="public-mobile-menu"
            aria-label={open ? landing.nav.closeMenu : landing.nav.openMenu}
            onClick={() => setOpen((v) => !v)}
          >
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </Button>
        </div>
      </nav>

      <div
        id="public-mobile-menu"
        className={cn(
          "border-t border-border/60 bg-background md:hidden",
          open ? "block" : "hidden",
        )}
      >
        <div className="flex flex-col gap-1 px-4 py-3">
          {navLinks.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              onClick={() => setOpen(false)}
              className="rounded-md px-3 py-3 text-sm font-medium text-muted-foreground transition-colors duration-150 hover:bg-muted hover:text-foreground"
            >
              {link.label}
            </Link>
          ))}
          <div className="mt-2 flex gap-2 border-t border-border/60 pt-3">
            <Button variant="outline" size="lg" className="flex-1" asChild>
              <Link href="/login" onClick={() => setOpen(false)}>
                {landing.nav.signIn}
              </Link>
            </Button>
            <Button size="lg" className="flex-1" asChild>
              <Link href="/signup" onClick={() => setOpen(false)}>
                {landing.nav.getStarted}
              </Link>
            </Button>
          </div>
        </div>
      </div>
    </header>
  );
}
