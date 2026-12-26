import type { Metadata } from "next";
import { LegalPage } from "@/components/LegalDocument";
import { pages } from "@/lib/site";
export const metadata: Metadata = {
  title: "Community Guidelines · ROVA",
  description: "What you can share in the ROVA community, what is not allowed, how to report content and how moderation, reviews and appeals work.",
  alternates: { canonical: pages.communityGuidelines },
};
export default function CommunityGuidelinesPage() {
  return <LegalPage name="community-guidelines" />;
}
