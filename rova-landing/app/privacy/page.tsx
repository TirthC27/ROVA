import type { Metadata } from "next";
import { LegalPage } from "@/components/LegalDocument";
import { pages } from "@/lib/site";
export const metadata: Metadata = {
  title: "Privacy Policy · ROVA",
  description: "What the ROVA website collects today, how the ROVA app will handle personal data when it is released, who receives it, how long it is kept and your rights.",
  alternates: { canonical: pages.privacy },
};
export default function PrivacyPolicyPage() {
  return <LegalPage name="privacy" />;
}
