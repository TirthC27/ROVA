import type { Metadata } from "next";
import { LegalPage } from "@/components/LegalDocument";
import { pages } from "@/lib/site";
export const metadata: Metadata = {
  title: "Refund and Cancellation Policy · ROVA",
  description: "How refunds, cancellation and Trip Pass work for ROVA paid features sold through Google Play, and the legal and platform rights that always apply.",
  alternates: { canonical: pages.refunds },
};
export default function RefundandCancellationPolicyPage() {
  return <LegalPage name="refunds" />;
}
