import type { Metadata } from "next";
import Link from "next/link";
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  ListChecks,
  Sparkles,
  UserCheck,
} from "lucide-react";

import {
  CtaBand,
  PageHero,
  SectionHeading,
} from "@/components/landing/public-ui";
import { Button } from "@/components/ui/button";
import { messages } from "@/lib/i18n/messages/en";

const landing = messages.landing;
const page = landing.pages.features;

export const metadata: Metadata = {
  title: "Features",
  description: landing.pages.features.subtitle,
};

const pillarIcons = [Bot, UserCheck, CheckCircle2];
const deepDiveIcons = [Sparkles, ListChecks, UserCheck];

export default function FeaturesPage() {
  return (
    <main className="flex-1">
      <PageHero eyebrow={page.eyebrow} title={page.title} subtitle={page.subtitle} />

      <section className="border-b border-border/60 bg-muted/40">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
          <div className="grid gap-4 sm:grid-cols-3">
            {page.pillars.map((pillar, index) => {
              const Icon = pillarIcons[index];
              return (
                <div
                  key={pillar.title}
                  className="flex flex-col gap-3 rounded-xl border border-border bg-card p-6 shadow-sm"
                >
                  <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <h2 className="text-base font-semibold">{pillar.title}</h2>
                  <p className="text-sm leading-relaxed text-muted-foreground">
                    {pillar.body}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <section>
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
          <SectionHeading
            eyebrow={landing.features.eyebrow}
            title={landing.features.title}
            subtitle={landing.features.subtitle}
          />
          <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {landing.features.items.map((item) => (
              <div
                key={item.title}
                className="flex flex-col gap-2 rounded-xl border border-border bg-card p-6 shadow-sm"
              >
                <h3 className="text-base font-semibold">{item.title}</h3>
                <p className="text-sm leading-relaxed text-muted-foreground">
                  {item.body}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="border-y border-border/60 bg-muted/40">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
          <SectionHeading
            eyebrow={landing.features.eyebrow}
            title={page.deepDiveTitle}
            subtitle={page.deepDiveSubtitle}
          />
          <div className="mt-12 grid gap-4 lg:grid-cols-3">
            {page.deepDives.map((item, index) => {
              const Icon = deepDiveIcons[index];
              return (
                <div
                  key={item.title}
                  className="flex flex-col gap-4 rounded-xl border border-border bg-card p-6 shadow-sm"
                >
                  <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <div className="flex flex-col gap-1.5">
                    <h3 className="text-lg font-semibold">{item.title}</h3>
                    <p className="text-sm leading-relaxed text-muted-foreground">
                      {item.body}
                    </p>
                  </div>
                  <ul className="flex flex-col gap-2">
                    {item.points.map((point) => (
                      <li
                        key={point}
                        className="flex items-start gap-2 text-sm text-muted-foreground"
                      >
                        <CheckCircle2
                          className="mt-0.5 h-4 w-4 shrink-0 text-primary"
                          aria-hidden="true"
                        />
                        {point}
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <CtaBand
        title={landing.cta.title}
        subtitle={landing.cta.subtitle}
      />

      <div className="mx-auto flex max-w-6xl justify-center px-4 pb-10 sm:px-6">
        <Button variant="ghost" asChild>
          <Link href="/how-it-works">
            {landing.previewLinks.howItWorks}
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        </Button>
      </div>
    </main>
  );
}
