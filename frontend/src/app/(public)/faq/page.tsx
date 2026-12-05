import type { Metadata } from "next";
import Link from "next/link";

import { FaqAccordion } from "@/components/landing/faq-accordion";
import { CtaBand, PageHero } from "@/components/landing/public-ui";
import { messages } from "@/lib/i18n/messages/en";

const landing = messages.landing;
const page = landing.pages.faq;

export const metadata: Metadata = {
  title: "FAQ",
  description: page.subtitle,
};

export default function FaqPage() {
  return (
    <main className="flex-1">
      <PageHero eyebrow={page.eyebrow} title={page.title} subtitle={page.subtitle} />

      <section className="border-b border-border/60">
        <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6 sm:py-24">
          <FaqAccordion items={landing.faq.items} />
          <p className="mt-8 text-center text-sm text-muted-foreground">
            {page.stillQuestions}{" "}
            <Link
              href="/contact"
              className="font-medium text-primary underline-offset-4 hover:underline"
            >
              {page.contactCta}
            </Link>
          </p>
        </div>
      </section>

      <CtaBand
        title={landing.cta.title}
        subtitle={landing.cta.subtitle}
        primaryLabel={landing.cta.primaryCta}
        secondaryLabel={page.contactCta}
        secondaryHref="/contact"
      />
    </main>
  );
}
