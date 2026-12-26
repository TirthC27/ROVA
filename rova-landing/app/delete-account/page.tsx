import type { Metadata } from "next";
import { LegalPage } from "@/components/LegalDocument";
import { pages } from "@/lib/site";
export const metadata: Metadata = {
  title: "Delete your account · ROVA",
  description: "How to delete your ROVA account in the app or by email, what is deleted, what is kept and for how long.",
  alternates: { canonical: pages.deleteAccount },
};
export default function DeleteyouraccountPage() {
  return <LegalPage name="delete-account" />;
}
