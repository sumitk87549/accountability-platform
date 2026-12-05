import type { Metadata } from "next";
import { CheckCircle2 } from "lucide-react";

import {
  CtaBand,
  PageHero,
  SectionHeading,
} from "@/components/landing/public-ui";
import { messages } from "@/lib/i18n/messages/en";

const landing = messages.landing;
const page = landing.pages.howItWorks;

export const metadata: Metadata = {
  title: "How it works",
  description: page.subtitle,
};

export default function HowItWorksPage() {
  return (
    <main className="flex-1">
      <PageHero eyebrow={page.eyebrow} title={page.title} subtitle={page.subtitle} />

      <section>
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
          <ol className="flex flex-col gap-4">
            {page.steps.map((step, index) => (
              <li
                key={step.title}
                className="grid gap-5 rounded-xl border border-border bg-card p-6 shadow-sm sm:grid-cols-[auto_1fr] sm:gap-8 sm:p-8"
              >
                <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-lg font-bold text-primary">
                  {index + 1}
                </span>
                <div className="flex flex-col gap-3">
                  <h2 className="text-xl font-semibold tracking-tight">
                    {step.title}
                  </h2>
                  <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
                    {step.body}
                  </p>
                  <ul className="mt-1 flex flex-col gap-2">
                    {step.points.map((point) => (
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
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="border-y border-border/60 bg-muted/40">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
          <SectionHeading
            eyebrow={page.eyebrow}
            title={page.week.title}
            subtitle={page.week.subtitle}
          />
          <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {page.week.items.map((item) => (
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

      <CtaBand
        title={landing.cta.title}
        subtitle={landing.cta.subtitle}
      />
    </main>
  );
}
