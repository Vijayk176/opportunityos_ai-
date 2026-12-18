import type { Metadata } from "next";
import { Suspense } from "react";

import { AdminPageFrame, AdminShell } from "@/components/admin/admin-shell";
import { NewListing } from "@/components/admin/new-listing";
import { api } from "@/lib/api";
import { cookieHeader } from "@/lib/session";

export const metadata: Metadata = { title: "Admin: new listing" };

async function Content() {
  const reference = await api.adminReference(await cookieHeader());
  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight">New listing</h1>
        <p className="text-muted-foreground">It is saved as an unverified draft. Students cannot see it until you publish it.</p>
      </div>
      <NewListing reference={reference} />
    </div>
  );
}

export default function NewListingPage() {
  return (
    <AdminPageFrame>
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
        <AdminShell path="/admin/opportunities/new" active="/admin/opportunities">
          <Content />
        </AdminShell>
      </Suspense>
    </AdminPageFrame>
  );
}
