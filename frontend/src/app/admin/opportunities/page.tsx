import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";
import { Plus } from "lucide-react";

import { AdminPageFrame, AdminShell } from "@/components/admin/admin-shell";
import { STATUS_LABELS, VERIFICATION_LABELS } from "@/components/admin/labels";
import { formatDate } from "@/components/opportunities/format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { api } from "@/lib/api";
import { cookieHeader } from "@/lib/session";
import type { ListingStatus } from "@/lib/types";

export const metadata: Metadata = { title: "Admin: listings" };

async function Listings({ searchParams }: PageProps<"/admin/opportunities">) {
  const sp = await searchParams;
  const status = typeof sp.status === "string" && sp.status in STATUS_LABELS ? sp.status : "";
  const q = typeof sp.q === "string" ? sp.q : "";
  const query = new URLSearchParams();
  if (status) query.set("status", status);
  if (q.trim()) query.set("q", q.trim());
  const rows = await api.adminOpportunities(await cookieHeader(), query);

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl font-semibold tracking-tight">Listings</h1>
        <Button asChild>
          <Link href="/admin/opportunities/new"><Plus aria-hidden /> New listing</Link>
        </Button>
      </div>
      <form className="flex flex-wrap items-end gap-2" role="search">
        <Input name="q" defaultValue={q} placeholder="Search title or organization" aria-label="Search listings" className="w-64" />
        <NativeSelect name="status" defaultValue={status} aria-label="Status" className="w-44">
          <option value="">All statuses</option>
          {(Object.keys(STATUS_LABELS) as ListingStatus[]).map((s) => (
            <option key={s} value={s}>{STATUS_LABELS[s]}</option>
          ))}
        </NativeSelect>
        <Button type="submit" variant="outline">Filter</Button>
      </form>
      <p className="text-sm text-muted-foreground">{rows.length} listing{rows.length === 1 ? "" : "s"}</p>
      <div className="overflow-x-auto rounded-xl border bg-card">
        <table className="w-full text-left text-sm">
          <thead className="bg-muted/50 text-muted-foreground">
            <tr>
              <th scope="col" className="px-3 py-2 font-medium">Title</th>
              <th scope="col" className="px-3 py-2 font-medium">Status</th>
              <th scope="col" className="px-3 py-2 font-medium">Verification</th>
              <th scope="col" className="px-3 py-2 font-medium">Deadline</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">Docs</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">Applications</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">Version</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className="border-t">
                <td className="px-3 py-2">
                  <Link href={`/admin/opportunities/${r.id}`} className="font-medium hover:underline">{r.title}</Link>
                  <div className="text-xs text-muted-foreground">
                    {r.organization_name} · {r.category_name}
                    {r.is_sample_data ? " · sample data" : ""}
                  </div>
                </td>
                <td className="px-3 py-2"><Badge variant={r.status === "published" ? "success" : "secondary"}>{STATUS_LABELS[r.status]}</Badge></td>
                <td className="px-3 py-2">
                  <Badge variant={r.verification_status === "verified" ? "success" : r.verification_status === "needs_review" ? "warning" : "outline"}>
                    {VERIFICATION_LABELS[r.verification_status]}
                  </Badge>
                </td>
                <td className="px-3 py-2 whitespace-nowrap">{r.is_rolling ? "Rolling" : r.deadline_at ? formatDate(r.deadline_at) : "Not set"}</td>
                <td className="px-3 py-2 text-right tabular-nums">{r.document_count}</td>
                <td className="px-3 py-2 text-right tabular-nums">{r.application_count}</td>
                <td className="px-3 py-2 text-right tabular-nums">{r.version}</td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={7} className="px-3 py-6 text-center text-muted-foreground">No listings match.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function AdminListingsPage(props: PageProps<"/admin/opportunities">) {
  return (
    <AdminPageFrame>
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
        <AdminShell path="/admin/opportunities" active="/admin/opportunities">
          <Listings {...props} />
        </AdminShell>
      </Suspense>
    </AdminPageFrame>
  );
}
