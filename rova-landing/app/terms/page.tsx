import type { Metadata } from "next";
import { LegalPage } from "@/components/LegalDocument";
import { pages } from "@/lib/site";
export const metadata: Metadata = {
  title: "Terms & Conditions · ROVA",
  description: "The terms for using the ROVA website and, once released, the ROVA app: accounts, crowd information, paid features, content, intellectual property, liability and disputes.",
  alternates: { canonical: pages.terms },
};
export default function TermsConditionsPage() {
  return <LegalPage name="terms" />;
}
