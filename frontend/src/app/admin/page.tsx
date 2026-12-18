import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";
import { AlertTriangle, ClipboardList, FileStack, ListChecks, Users } from "lucide-react";

import { AdminPageFrame, AdminShell } from "@/components/admin/admin-shell";
import { STATUS_LABELS, VERIFICATION_LABELS } from "@/components/admin/labels";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { cookieHeader } from "@/lib/session";
import type { ListingStatus, VerificationStatus } from "@/lib/types";

export const metadata: Metadata = { title: "Admin overview" };

function Breakdown<K extends string>({ title, data, labels }: { title: string; data: Record<string, number>; labels: Record<K, string> }) {
  return (
    <Card className="gap-3">
      <CardHeader>
        <CardTitle className="text-base">{title}</CardTitle>
      </CardHeader>
      <dl className="grid grid-cols-[1fr_auto] gap-y-1 text-sm">
        {(Object.keys(labels) as K[]).map((k) => (
          <div key={k} className="contents">
            <dt className="text-muted-foreground">{labels[k]}</dt>
            <dd className="text-right font-medium tabular-nums">{data[k] ?? 0}</dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}

/** Every number is counted by the API from the live database. */
async function Overview() {
  const o = await api.adminOverview(await cookieHeader());
  const tiles = [
    { label: "Students", value: o.users_by_role.student ?? 0, icon: Users },
    { label: "Published listings", value: o.listings_by_status.published ?? 0, icon: ListChecks },
    { label: "Applications tracked", value: o.applications_total, icon: ClipboardList },
    { label: "Documents", value: Object.values(o.documents_by_review).reduce((a, b) => a + b, 0), icon: FileStack },
  ];
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl font-semibold tracking-tight">Admin overview</h1>
        <Button asChild>
          <Link href="/admin/opportunities/new">New listing</Link>
        </Button>
      </div>
      <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {tiles.map(({ label, value, icon: Icon }) => (
          <Card key={label} className="gap-1 p-5">
            <Icon className="size-5 text-accent" aria-hidden />
            <dd className="text-3xl font-semibold tabular-nums">{value}</dd>
            <dt className="text-sm text-muted-foreground">{label}</dt>
          </Card>
        ))}
      </dl>
      {o.published_needing_review > 0 && (
        <p role="status" className="flex items-center gap-2 rounded-lg border border-warning/60 bg-warning/15 p-3 text-sm">
          <AlertTriangle className="size-4" aria-hidden />
          {o.published_needing_review} published listing{o.published_needing_review === 1 ? " needs" : "s need"} review.
          <Link href="/admin/opportunities?status=published" className="underline">Open listings</Link>
        </p>
      )}
      <div className="grid gap-4 md:grid-cols-3">
        <Breakdown<ListingStatus> title="Listings by status" data={o.listings_by_status} labels={STATUS_LABELS} />
        <Breakdown<VerificationStatus> title="Listings by verification" data={o.listings_by_verification} labels={VERIFICATION_LABELS} />
        <Card className="gap-3">
          <CardHeader>
            <CardTitle className="text-base">Coming up</CardTitle>
          </CardHeader>
          <p className="text-sm">
            <span className="text-2xl font-semibold tabular-nums">{o.deadlines_next_14_days}</span>{" "}
            <span className="text-muted-foreground">published deadline{o.deadlines_next_14_days === 1 ? "" : "s"} in the next 14 days</span>
          </p>
        </Card>
      </div>
    </div>
  );
}

export default function AdminPage() {
  return (
    <AdminPageFrame>
      <Suspense fallback={<div className="h-48 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
        <AdminShell path="/admin" active="/admin">
          <Overview />
        </AdminShell>
      </Suspense>
    </AdminPageFrame>
  );
}
