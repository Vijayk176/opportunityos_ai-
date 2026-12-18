import type { Metadata } from "next";
import { Suspense } from "react";
import { notFound } from "next/navigation";

import { AdminPageFrame, AdminShell } from "@/components/admin/admin-shell";
import { ListingEditor } from "@/components/admin/listing-editor";
import { api, ApiError } from "@/lib/api";
import { cookieHeader } from "@/lib/session";

export const metadata: Metadata = { title: "Admin: edit listing" };

async function Content({ params }: PageProps<"/admin/opportunities/[id]">) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  const cookie = await cookieHeader();
  const listing = await api.adminOpportunity(Number(id), cookie).catch((error) => {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  });
  const reference = await api.adminReference(cookie);
  return <ListingEditor initial={listing} reference={reference} />;
}

export default function EditListingPage(props: PageProps<"/admin/opportunities/[id]">) {
  return (
    <AdminPageFrame>
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
        <AdminShell path="/admin/opportunities" active="/admin/opportunities">
          <Content {...props} />
        </AdminShell>
      </Suspense>
    </AdminPageFrame>
  );
}
