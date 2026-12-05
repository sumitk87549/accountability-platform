import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, GraduationCap, HelpCircle, ShieldCheck } from "lucide-react";

import { CtaBand, PageHero } from "@/components/landing/public-ui";
import { Button } from "@/components/ui/button";
import { messages } from "@/lib/i18n/messages/en";

const landing = messages.landing;
const page = landing.pages.contact;

export const metadata: Metadata = {
  title: "Contact",
  description: page.subtitle,
};

const cardIcons = [GraduationCap, ShieldCheck, HelpCircle];

export default function ContactPage() {
  return (
    <main className="flex-1">
      <PageHero eyebrow={page.eyebrow} title={page.title} subtitle={page.subtitle} />

      <section>
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
          <div className="grid gap-4 sm:grid-cols-3">
            {page.cards.map((card, index) => {
              const Icon = cardIcons[index];
              return (
                <div
                  key={card.title}
                  className="flex flex-col gap-3 rounded-xl border border-border bg-card p-6 shadow-sm"
                >
                  <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <h2 className="text-base font-semibold">{card.title}</h2>
                  <p className="text-sm leading-relaxed text-muted-foreground">
                    {card.body}
                  </p>
                  <div className="mt-auto pt-2">
                    <Button variant="outline" size="sm" asChild>
                      <Link href={card.href}>
                        {card.ctaLabel}
                        <ArrowRight className="h-4 w-4" aria-hidden="true" />
                      </Link>
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
          <p className="mx-auto mt-10 max-w-2xl rounded-xl border border-border bg-muted/40 p-5 text-center text-sm leading-relaxed text-muted-foreground">
            {page.emailNote}
          </p>
        </div>
      </section>

      <CtaBand
        title={landing.cta.title}
        subtitle={landing.cta.subtitle}
      />
    </main>
  );
}
