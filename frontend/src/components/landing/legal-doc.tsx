import Link from "next/link";
import { AlertTriangle } from "lucide-react";

import { PageHero } from "@/components/landing/public-ui";
import { messages } from "@/lib/i18n/messages/en";

const landing = messages.landing;

type LegalSection = {
  title: string;
  paragraphs: readonly string[];
};

export function LegalDoc({
  eyebrow,
  title,
  subtitle,
  draftNotice,
  effectiveDate,
  sections,
}: {
  eyebrow: string;
  title: string;
  subtitle: string;
  draftNotice: string;
  effectiveDate: string;
  sections: readonly LegalSection[];
}) {
  return (
    <main className="flex-1">
      <PageHero eyebrow={eyebrow} title={title} subtitle={subtitle} />

      <section>
        <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6 sm:py-24">
          <div className="flex flex-col gap-4 rounded-xl border border-accent/40 bg-accent/10 p-5">
            <p className="flex items-start gap-2 text-sm font-medium text-foreground">
              <AlertTriangle
                className="mt-0.5 h-4 w-4 shrink-0 text-accent"
                aria-hidden="true"
              />
              {draftNotice}
            </p>
            <p className="text-xs text-muted-foreground">{effectiveDate}</p>
          </div>

          <article className="mt-10 flex flex-col gap-8">
            {sections.map((section) => (
              <div key={section.title} className="flex flex-col gap-2">
                <h2 className="text-lg font-semibold tracking-tight">
                  {section.title}
                </h2>
                {section.paragraphs.map((paragraph) => (
                  <p
                    key={paragraph}
                    className="text-sm leading-relaxed text-muted-foreground"
                  >
                    {paragraph}
                  </p>
                ))}
              </div>
            ))}
          </article>

          <p className="mt-12 text-sm text-muted-foreground">
            {landing.footer.legalHeading}:{" "}
            <Link href="/terms" className="underline-offset-4 hover:underline">
              {landing.footer.terms}
            </Link>
            {" · "}
            <Link href="/privacy" className="underline-offset-4 hover:underline">
              {landing.footer.privacy}
            </Link>
          </p>
        </div>
      </section>
    </main>
  );
}
