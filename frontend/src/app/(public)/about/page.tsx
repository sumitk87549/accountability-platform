import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, HeartHandshake, ShieldCheck, Sparkles, Target } from "lucide-react";

import { CtaBand, PageHero, SectionHeading } from "@/components/landing/public-ui";
import { Button } from "@/components/ui/button";
import { messages } from "@/lib/i18n/messages/en";

const landing = messages.landing;
const page = landing.pages.about;

export const metadata: Metadata = {
  title: "About",
  description: page.subtitle,
};

const principleIcons = [Target, HeartHandshake, Sparkles, ShieldCheck];

export default function AboutPage() {
  return (
    <main className="flex-1">
      <PageHero eyebrow={page.eyebrow} title={page.title} subtitle={page.subtitle} />

      <section>
        <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6 sm:py-24">
          <div className="flex flex-col gap-4">
            <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">
              {page.mission.title}
            </h2>
            <p className="text-base leading-relaxed text-muted-foreground sm:text-lg">
              {page.mission.body}
            </p>
          </div>
        </div>
      </section>

      <section className="border-y border-border/60 bg-muted/40">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
          <SectionHeading
            eyebrow={page.eyebrow}
            title={page.principlesTitle}
            subtitle={page.principlesSubtitle}
          />
          <div className="mt-12 grid gap-4 sm:grid-cols-2">
            {page.principles.map((principle, index) => {
              const Icon = principleIcons[index];
              return (
                <div
                  key={principle.title}
                  className="flex flex-col gap-3 rounded-xl border border-border bg-card p-6 shadow-sm"
                >
                  <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <h3 className="text-base font-semibold">{principle.title}</h3>
                  <p className="text-sm leading-relaxed text-muted-foreground">
                    {principle.body}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <section>
        <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6 sm:py-24">
          <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">
            {page.notTitle}
          </h2>
          <ul className="mt-6 flex flex-col gap-3">
            {page.notItems.map((item) => (
              <li
                key={item}
                className="flex items-start gap-3 rounded-xl border border-border bg-card p-4 text-sm text-muted-foreground shadow-sm"
              >
                <ArrowRight
                  className="mt-0.5 h-4 w-4 shrink-0 text-primary"
                  aria-hidden="true"
                />
                {item}
              </li>
            ))}
          </ul>
          <div className="mt-10 flex flex-col gap-3 sm:flex-row">
            <Button size="lg" asChild>
              <Link href="/how-it-works">
                {landing.previewLinks.howItWorks}
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </Button>
            <Button size="lg" variant="outline" asChild>
              <Link href="/features">{landing.footer.features}</Link>
            </Button>
          </div>
        </div>
      </section>

      <CtaBand
        title={landing.cta.title}
        subtitle={landing.cta.subtitle}
      />
    </main>
  );
}
