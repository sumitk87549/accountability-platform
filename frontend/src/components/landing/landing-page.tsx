import Link from "next/link";
import {
  ArrowRight,
  CalendarCheck,
  CheckCircle2,
  ClipboardCheck,
  ListChecks,
  MessageSquare,
  Sparkles,
  TrendingUp,
  UserCheck,
} from "lucide-react";

import { FaqAccordion } from "@/components/landing/faq-accordion";
import {
  CtaBand,
  SectionHeading,
} from "@/components/landing/public-ui";
import { Button } from "@/components/ui/button";
import { messages, t } from "@/lib/i18n/messages/en";

const landing = messages.landing;
const mock = landing.preview.mock;

const featureIcons = [
  Sparkles,
  CalendarCheck,
  ListChecks,
  ClipboardCheck,
  UserCheck,
  TrendingUp,
];

function HeroVisual() {
  return (
    <div
      aria-hidden="true"
      className="relative mx-auto w-full max-w-4xl"
    >
      <div className="absolute -inset-x-8 -top-8 h-40 bg-primary/5 blur-3xl" />
      <div className="relative overflow-hidden rounded-2xl border border-border bg-card shadow-md">
        <div className="flex items-center gap-1.5 border-b border-border px-4 py-3">
          <span className="h-2.5 w-2.5 rounded-full bg-muted-foreground/30" />
          <span className="h-2.5 w-2.5 rounded-full bg-muted-foreground/30" />
          <span className="h-2.5 w-2.5 rounded-full bg-muted-foreground/30" />
          <span className="ml-3 text-xs text-muted-foreground">
            {messages.appName}
          </span>
        </div>
        <div className="grid gap-4 p-4 sm:p-6 lg:grid-cols-[1fr_1.2fr]">
          <div className="flex flex-col gap-4 rounded-xl border border-border bg-background p-4">
            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                {t("dashboard.goal.title")}
              </p>
              <p className="mt-1 text-sm font-semibold leading-snug">
                {mock.goalTitle}
              </p>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {[mock.level, mock.minutesPerDay, mock.duration].map((chip) => (
                <span
                  key={chip}
                  className="rounded-full border border-border bg-muted px-2.5 py-1 text-xs font-medium text-muted-foreground"
                >
                  {chip}
                </span>
              ))}
            </div>
            <div>
              <div className="mb-1.5 flex items-center justify-between text-xs text-muted-foreground">
                <span>{mock.progressLabel}</span>
                <span>12 / 36</span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-muted">
                <div className="h-full w-1/3 rounded-full bg-primary" />
              </div>
            </div>
            <div className="mt-auto rounded-lg border border-border bg-card p-3">
              <p className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />
                {t("checkin.title")}
              </p>
              <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
                {landing.preview.checkinBody}
              </p>
            </div>
          </div>

          <div className="flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <p className="text-sm font-semibold">{t("dashboard.focus.title")}</p>
              <span className="rounded-full bg-muted px-2.5 py-1 text-xs font-medium text-muted-foreground">
                {mock.sprintLabel}
              </span>
            </div>
            <div className="rounded-xl border border-border bg-background p-4">
              <p className="text-sm font-medium">{mock.focusTask}</p>
              <p className="mt-1 text-xs text-muted-foreground">
                {t("board.minutes")} · {mock.minutesPerDay}
              </p>
              <div className="mt-3 flex gap-2">
                <span className="rounded-md bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground">
                  {t("board.colDoing")}
                </span>
                <span className="rounded-md border border-border px-3 py-1.5 text-xs font-medium text-muted-foreground">
                  {t("board.colDone")}
                </span>
              </div>
            </div>
            <div className="grid grid-cols-3 gap-2">
              {[
                { label: t("board.colTodo"), count: 4 },
                { label: t("board.colDoing"), count: 1 },
                { label: t("board.colDone"), count: 2 },
              ].map((col) => (
                <div
                  key={col.label}
                  className="rounded-lg border border-border bg-background p-2.5"
                >
                  <p className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
                    {col.label}
                  </p>
                  <p className="mt-1 text-lg font-semibold">{col.count}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function ProblemSection() {
  return (
    <section className="border-y border-border/60 bg-muted/40">
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
        <SectionHeading
          eyebrow={landing.problem.eyebrow}
          title={landing.problem.title}
          subtitle={landing.problem.subtitle}
        />
        <div className="mx-auto mt-10 grid max-w-4xl gap-4 sm:grid-cols-2">
          {landing.problem.cards.map((card) => (
            <div
              key={card.title}
              className="rounded-xl border border-border bg-card p-6 shadow-sm"
            >
              <h3 className="text-base font-semibold">{card.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                {card.body}
              </p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

function PreviewLink({ href, label }: { href: string; label: string }) {
  return (
    <div className="mt-10 flex justify-center">
      <Button variant="outline" asChild>
        <Link href={href}>
          {label}
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </Link>
      </Button>
    </div>
  );
}

function FeaturesPreviewSection() {
  return (
    <section
      id="features"
      className="scroll-mt-20 border-y border-border/60 bg-muted/40"
    >
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
        <SectionHeading
          eyebrow={landing.features.eyebrow}
          title={landing.features.title}
          subtitle={landing.features.subtitle}
        />
        <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {landing.features.items.slice(0, 3).map((item, index) => {
            const Icon = featureIcons[index];
            return (
              <div
                key={item.title}
                className="flex flex-col gap-3 rounded-xl border border-border bg-card p-6 shadow-sm"
              >
                <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <h3 className="text-base font-semibold">{item.title}</h3>
                <p className="text-sm leading-relaxed text-muted-foreground">
                  {item.body}
                </p>
              </div>
            );
          })}
        </div>
        <PreviewLink
          href="/features"
          label={landing.previewLinks.features}
        />
      </div>
    </section>
  );
}

function HowItWorksPreviewSection() {
  return (
    <section id="how-it-works" className="scroll-mt-20">
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
        <SectionHeading
          eyebrow={landing.how.eyebrow}
          title={landing.how.title}
          subtitle={landing.how.subtitle}
        />
        <ol className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {landing.how.steps.map((step, index) => (
            <li
              key={step.title}
              className="relative flex flex-col gap-3 rounded-xl border border-border bg-card p-5 shadow-sm"
            >
              <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary/10 text-sm font-bold text-primary">
                {index + 1}
              </span>
              <h3 className="text-sm font-semibold">{step.title}</h3>
              <p className="text-sm leading-relaxed text-muted-foreground">
                {step.body}
              </p>
            </li>
          ))}
        </ol>
        <PreviewLink
          href="/how-it-works"
          label={landing.previewLinks.howItWorks}
        />
      </div>
    </section>
  );
}

function FaqPreviewSection() {
  return (
    <section
      id="faq"
      className="scroll-mt-20 border-t border-border/60 bg-muted/40"
    >
      <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6 sm:py-24">
        <SectionHeading
          eyebrow={landing.faq.eyebrow}
          title={landing.faq.title}
          subtitle={landing.faq.subtitle}
        />
        <div className="mt-10">
          <FaqAccordion items={landing.faq.items.slice(0, 4)} />
        </div>
        <PreviewLink href="/faq" label={landing.previewLinks.faq} />
      </div>
    </section>
  );
}

export function LandingPage() {
  return (
    <main className="flex-1">
      <section className="relative overflow-hidden">
        <div className="absolute inset-x-0 top-0 h-72 bg-gradient-to-b from-primary/5 to-transparent" />
        <div className="relative mx-auto max-w-6xl px-4 pb-16 pt-16 sm:px-6 sm:pb-24 sm:pt-24">
          <div className="mx-auto flex max-w-3xl flex-col items-center gap-6 text-center">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-muted-foreground shadow-sm">
              <CheckCircle2
                className="h-3.5 w-3.5 text-primary"
                aria-hidden="true"
              />
              {landing.hero.eyebrow}
            </span>
            <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl lg:text-6xl">
              {landing.hero.title}
            </h1>
            <p className="max-w-2xl text-base leading-relaxed text-muted-foreground sm:text-lg">
              {landing.hero.subtitle}
            </p>
            <div className="flex flex-col gap-3 sm:flex-row">
              <Button size="lg" asChild>
                <Link href="/signup">
                  {landing.hero.primaryCta}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </Button>
              <Button size="lg" variant="outline" asChild>
                <Link href="/how-it-works">{landing.hero.secondaryCta}</Link>
              </Button>
            </div>
          </div>
          <div className="mt-14 sm:mt-20">
            <HeroVisual />
          </div>
        </div>
      </section>

      <ProblemSection />
      <FeaturesPreviewSection />
      <HowItWorksPreviewSection />
      <FaqPreviewSection />
      <CtaBand
        title={landing.cta.title}
        subtitle={landing.cta.subtitle}
      />
    </main>
  );
}
