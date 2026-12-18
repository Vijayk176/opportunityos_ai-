import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Bookmark } from "lucide-react";

import { OpportunityCard } from "@/components/opportunities/opportunity-card";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { cookieHeader, getCurrentUser } from "@/lib/session";

export const metadata: Metadata = { title: "Saved opportunities" };

async function SavedContent() {
  const user = await getCurrentUser();
  if (!user) redirect("/login?next=/saved");
  const saved = await api.savedOpportunities(await cookieHeader());

  if (saved.length === 0) {
    return (
      <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed p-10 text-center">
        <Bookmark className="size-8 text-muted-foreground" aria-hidden />
        <p className="font-medium">You have not saved anything yet</p>
        <p className="max-w-md text-sm text-muted-foreground">Press Save on any opportunity to keep it here.</p>
        <Button asChild>
          <Link href="/opportunities">Discover opportunities</Link>
        </Button>
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-muted-foreground">
        {saved.length} saved. Closed ones stay here, clearly marked, so nothing disappears without you knowing.
      </p>
      <ul className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {saved.map((o) => (
          <li key={o.id}>
            <OpportunityCard opportunity={o} isLoggedIn returnTo="/saved" />
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function SavedPage() {
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-semibold tracking-tight">Saved opportunities</h1>
      <Suspense fallback={<div className="h-64 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
        <SavedContent />
      </Suspense>
    </div>
  );
}
