import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";
import { Bell, BellRing, Eye, FlaskConical, Send } from "lucide-react";

import { AdminPageFrame, AdminShell } from "@/components/admin/admin-shell";
import { CategoryChart, DeadlinesChart, WeeklyActivityChart } from "@/components/admin/analytics-charts";
import { RunRemindersButton } from "@/components/admin/run-reminders-button";
import { StatusChart } from "@/components/applications/status-chart";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { cookieHeader } from "@/lib/session";

export const metadata: Metadata = { title: "Admin analytics" };

/** Every value on this page is a SQL aggregate computed by the API at request time. Nothing is hardcoded. */
async function Analytics() {
  const a = await api.adminAnalytics(await cookieHeader());
  const n = a.notifications;
  const tiles = [
    { label: "Notifications created", value: n.total, icon: Bell },
    { label: "Deadline reminders", value: n.deadline_reminders, icon: BellRing },
    { label: "Opened (read)", value: n.total === 0 ? "0" : `${n.read} (${Math.round((n.read / n.total) * 100)}%)`, icon: Eye },
    { label: "Created in the last 7 days", value: n.last_7_days, icon: Send },
  ];
  const totalApplications = a.application_funnel.reduce((s, r) => s + r.count, 0);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-semibold tracking-tight">Analytics</h1>
        <p className="text-sm text-muted-foreground">
          Calculated live from the database on every visit.
        </p>
        {a.sample_data_only && (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <FlaskConical className="size-4" aria-hidden /> All published listings are clearly labelled sample data.
          </p>
        )}
      </div>

      <Card className="gap-4">
        <CardHeader>
          <CardTitle className="text-base">Activity per week (last {a.weeks} weeks)</CardTitle>
          <CardDescription>Weeks with no activity are shown as 0 (generate_series), not left out.</CardDescription>
        </CardHeader>
        <WeeklyActivityChart weekly={a.weekly} />
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="gap-4">
          <CardHeader>
            <CardTitle className="text-base">Applications by stage</CardTitle>
            <CardDescription>{totalApplications} tracked by all students together.</CardDescription>
          </CardHeader>
          <StatusChart byStatus={a.application_funnel} />
        </Card>
        <Card className="gap-4">
          <CardHeader>
            <CardTitle className="text-base">Published deadlines in the next 8 weeks</CardTitle>
            <CardDescription>Rolling listings have no deadline and are not counted.</CardDescription>
          </CardHeader>
          <DeadlinesChart weeks={a.deadlines_by_week} />
        </Card>
      </div>

      <Card className="gap-4">
        <CardHeader>
          <CardTitle className="text-base">Listings by category</CardTitle>
        </CardHeader>
        {a.listings_by_category.length === 0 ? (
          <p className="text-sm text-muted-foreground">No listings yet.</p>
        ) : (
          <CategoryChart rows={a.listings_by_category} />
        )}
      </Card>

      <div className="grid gap-6 lg:grid-cols-[1fr_1fr]">
        <Card className="gap-4">
          <CardHeader>
            <CardTitle className="text-base">Most interest</CardTitle>
            <CardDescription>Saves plus tracked applications, ranked with DENSE_RANK() (ties share a rank).</CardDescription>
          </CardHeader>
          {a.most_interest.length === 0 ? (
            <p className="text-sm text-muted-foreground">No student has saved or tracked a published listing yet.</p>
          ) : (
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b text-muted-foreground">
                  <th scope="col" className="py-1 pr-3 font-medium">#</th>
                  <th scope="col" className="py-1 pr-3 font-medium">Listing</th>
                  <th scope="col" className="py-1 pr-3 text-right font-medium">Saves</th>
                  <th scope="col" className="py-1 text-right font-medium">Tracked</th>
                </tr>
              </thead>
              <tbody>
                {a.most_interest.map((r) => (
                  <tr key={r.id} className="border-b last:border-0">
                    <td className="py-1.5 pr-3 tabular-nums">{r.rank}</td>
                    <td className="py-1.5 pr-3">
                      <Link href={`/opportunities/${r.slug}`} className="hover:underline">{r.title}</Link>
                    </td>
                    <td className="py-1.5 pr-3 text-right tabular-nums">{r.saves}</td>
                    <td className="py-1.5 text-right tabular-nums">{r.applications}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
        <Card className="gap-4">
          <CardHeader>
            <CardTitle className="text-base">Notifications</CardTitle>
            <CardDescription>
              Each reminder has a dedupe key with a UNIQUE constraint, so it can never be sent twice.
            </CardDescription>
          </CardHeader>
          <dl className="grid grid-cols-2 gap-3">
            {tiles.map(({ label, value, icon: Icon }) => (
              <div key={label} className="flex flex-col gap-0.5 rounded-lg border p-3">
                <Icon className="size-4 text-accent" aria-hidden />
                <dd className="text-2xl font-semibold tabular-nums">{value}</dd>
                <dt className="text-xs text-muted-foreground">{label}</dt>
              </div>
            ))}
          </dl>
          <RunRemindersButton />
        </Card>
      </div>
    </div>
  );
}

export default function AdminAnalyticsPage() {
  return (
    <AdminPageFrame>
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
        <AdminShell path="/admin/analytics" active="/admin/analytics">
          <Analytics />
        </AdminShell>
      </Suspense>
    </AdminPageFrame>
  );
}
