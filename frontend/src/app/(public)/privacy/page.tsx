import type { Metadata } from "next";

import { LegalDoc } from "@/components/landing/legal-doc";
import { messages } from "@/lib/i18n/messages/en";

const page = messages.landing.pages.privacy;

export const metadata: Metadata = {
  title: "Privacy Policy",
  description: page.subtitle,
};

export default function PrivacyPage() {
  return (
    <LegalDoc
      eyebrow={page.eyebrow}
      title={page.title}
      subtitle={page.subtitle}
      draftNotice={page.draftNotice}
      effectiveDate={page.effectiveDate}
      sections={page.sections}
    />
  );
}
