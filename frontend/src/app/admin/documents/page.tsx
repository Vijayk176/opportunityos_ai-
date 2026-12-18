import type { Metadata } from "next";
import { Suspense } from "react";

import { AdminPageFrame, AdminShell } from "@/components/admin/admin-shell";
import { DocumentsManager } from "@/components/admin/documents-manager";
import { api } from "@/lib/api";
import { cookieHeader } from "@/lib/session";

export const metadata: Metadata = { title: "Admin: documents" };

async function Content() {
  const cookie = await cookieHeader();
  const [documents, listings] = await Promise.all([
    api.adminDocuments(cookie),
    api.adminOpportunities(cookie, new URLSearchParams()),
  ]);
  const options = listings.map((l) => ({ value: String(l.id), label: l.title }));
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-3xl font-semibold tracking-tight">Official documents</h1>
      <DocumentsManager initial={documents} opportunities={options} />
    </div>
  );
}

export default function AdminDocumentsPage() {
  return (
    <AdminPageFrame>
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
        <AdminShell path="/admin/documents" active="/admin/documents">
          <Content />
        </AdminShell>
      </Suspense>
    </AdminPageFrame>
  );
}
