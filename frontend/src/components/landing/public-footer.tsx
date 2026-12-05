import Link from "next/link";

import { CopyrightYear } from "@/components/landing/copyright-year";
import { messages } from "@/lib/i18n/messages/en";

const landing = messages.landing;
const footer = landing.footer;

const columns = [
  {
    heading: footer.productHeading,
    links: [
      { href: "/features", label: footer.features },
      { href: "/how-it-works", label: footer.howItWorks },
      { href: "/faq", label: footer.faq },
    ],
  },
  {
    heading: footer.companyHeading,
    links: [
      { href: "/about", label: footer.about },
      { href: "/contact", label: footer.contact },
    ],
  },
  {
    heading: footer.legalHeading,
    links: [
      { href: "/terms", label: footer.terms },
      { href: "/privacy", label: footer.privacy },
    ],
  },
];

export function PublicFooter() {
  return (
    <footer className="border-t border-border/60">
      <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
        <div className="flex flex-col gap-10 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex max-w-xs flex-col gap-2">
            <Link
              href="/"
              className="text-sm font-semibold tracking-tight hover:underline"
            >
              {messages.appName}
            </Link>
            <p className="text-sm text-muted-foreground">{footer.tagline}</p>
          </div>
          <nav
            className="grid grid-cols-2 gap-10 sm:grid-cols-3"
            aria-label="Footer"
          >
            {columns.map((column) => (
              <div key={column.heading} className="flex flex-col gap-2">
                <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  {column.heading}
                </p>
                {column.links.map((link) => (
                  <Link
                    key={link.href}
                    href={link.href}
                    className="py-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
                  >
                    {link.label}
                  </Link>
                ))}
              </div>
            ))}
          </nav>
        </div>
        <div className="mt-10 flex flex-col gap-1 border-t border-border/60 pt-6 text-xs text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
          <p>
            <CopyrightYear />
            {footer.copyright}
          </p>
          <Link href="/" className="hover:text-foreground">
            {footer.backHome}
          </Link>
        </div>
      </div>
    </footer>
  );
}
