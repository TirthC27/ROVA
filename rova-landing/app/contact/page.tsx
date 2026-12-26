import type { Metadata } from "next";
import { LegalPage } from "@/components/LegalDocument";
import { pages } from "@/lib/site";
export const metadata: Metadata = {
  title: "Contact · ROVA",
  description: "How to reach ROVA for support, privacy requests, account deletion, complaints, reports and business enquiries.",
  alternates: { canonical: pages.contact },
};
export default function ContactPage() {
  return <LegalPage name="contact" />;
}
