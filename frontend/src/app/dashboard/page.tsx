import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Activity, CalendarClock, ShieldCheck, Sparkles, UserRound } from "lucide-react";

import { StatusChart } from "@/components/applications/status-chart";
import { formatDate } from "@/components/opportunities/format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { cookieHeader, getCurrentUser } from "@/lib/session";

export const metadata: Metadata = { title: "Dashboard" };

const dateFormat = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" });

async function DashboardContent() {
  const user = await getCurrentUser();
  if (!user) redirect("/login?next=/dashboard");

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-3xl font-semibold tracking-tight">Welcome, {user.full_name.split(" ")[0]}</h1>
        <Badge variant={user.role === "admin" ? "default" : "accent"}>{user.role === "admin" ? "Administrator" : "Student"}</Badge>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <UserRound className="size-5 text-accent" aria-hidden /> Your account
            </CardTitle>
            <CardDescription>Loaded from the API using your secure session cookie.</CardDescription>
          </CardHeader>
          <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
            <dt className="text-muted-foreground">Email</dt>
            <dd>{user.email}</dd>
            <dt className="text-muted-foreground">Member since</dt>
            <dd>{dateFormat.format(new Date(user.created_at))}</dd>
            <dt className="text-muted-foreground">Last login</dt>
            <dd>{user.last_login_at ? dateFormat.format(new Date(user.last_login_at)) : "This is your first session"}</dd>
          </dl>
        </Card>

        {user.role === "admin" ? (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <ShieldCheck className="size-5 text-accent" aria-hidden /> Administration
              </CardTitle>
              <CardDescription>Manage the platform. Only administrators can open this area.</CardDescription>
            </CardHeader>
            <Button asChild className="self-start">
              <Link href="/admin">Open admin overview</Link>
            </Button>
          </Card>
        ) : (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Activity className="size-5 text-accent" aria-hidden /> Find opportunities
              </CardTitle>
              <CardDescription>
                Complete your profile to see, rule by rule, which listings you qualify for. Then save or track them.
              </CardDescription>
            </CardHeader>
            <div className="flex flex-wrap gap-2">
              <Button asChild>
                <Link href="/opportunities">Discover</Link>
              </Button>
              <Button variant="outline" asChild>
                <Link href="/saved">My saved list</Link>
              </Button>
              <Button variant="outline" asChild>
                <Link href="/profile">My profile</Link>
              </Button>
            </div>
          </Card>
        )}
      </div>

      {user.role === "student" && (
        <>
          <TopPicks />
          <ApplicationOverview />
        </>
      )}
    </div>
  );
}

/** Top three recommendations. Optional: if the AI model is unavailable, the card says so. */
async function TopPicks() {
  const data = await api.recommendations(await cookieHeader(), 3).catch(() => null);
  return (
    <section aria-labelledby="picks-heading" className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h2 id="picks-heading" className="flex items-center gap-2 text-xl font-semibold">
          <Sparkles className="size-5 text-accent" aria-hidden /> Top picks for you
        </h2>
        {data && data.items.length > 0 && (
          <Button variant="outline" size="sm" asChild>
            <Link href="/recommendations">See all and why</Link>
          </Button>
        )}
      </div>
      {data === null ? (
        <p className="text-sm text-muted-foreground">Recommendations are unavailable right now.</p>
      ) : !data.has_preferences ? (
        <p className="text-sm text-muted-foreground">
          Add your interests and preferences on your <Link href="/profile" className="underline">profile</Link> to get
          personal recommendations.
        </p>
      ) : data.items.length === 0 ? (
        <p className="text-sm text-muted-foreground">No open listings match your profile yet.</p>
      ) : (
        <ul className="grid gap-4 md:grid-cols-3">
          {data.items.map((item) => (
            <li key={item.id}>
              <Card className="h-full gap-2 p-5">
                <Link href={`/opportunities/${item.slug}`} className="font-medium leading-snug hover:underline">
                  {item.title}
                </Link>
                <p className="text-xs text-muted-foreground">{item.reasons[0]}</p>
                <p className="mt-auto text-xs text-muted-foreground">
                  {item.eligibility === "eligible" ? "You meet the requirements" : "Possibly eligible"}
                </p>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

const KIND_LABEL = { official: "Official deadline", personal: "Your target", task: "Checklist" } as const;

/** All numbers below are calculated by the API from the student's own rows. */
async function ApplicationOverview() {
  const stats = await api.applicationStats(await cookieHeader());
  if (stats.total === 0) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Your applications</CardTitle>
          <CardDescription>
            Nothing tracked yet. Open an opportunity and press Track application. Your stages, checklist and deadlines
            will appear here.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }
  const tiles = [
    { label: "Active applications", value: stats.active },
    { label: "Tracked in total", value: stats.total },
    { label: "Open checklist items", value: stats.open_tasks },
  ];
  return (
    <section aria-labelledby="applications-heading" className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h2 id="applications-heading" className="text-xl font-semibold">Your applications</h2>
        <Button variant="outline" size="sm" asChild>
          <Link href="/applications">View all</Link>
        </Button>
      </div>
      <dl className="grid gap-4 sm:grid-cols-3">
        {tiles.map((t) => (
          <Card key={t.label} className="gap-1 p-5">
            <dt className="text-sm text-muted-foreground">{t.label}</dt>
            <dd className="text-3xl font-semibold tabular-nums">{t.value}</dd>
          </Card>
        ))}
      </dl>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Applications by stage</CardTitle>
          </CardHeader>
          <StatusChart byStatus={stats.by_status} />
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <CalendarClock className="size-5 text-accent" aria-hidden /> Due in the next 30 days
            </CardTitle>
          </CardHeader>
          {stats.upcoming.length === 0 ? (
            <p className="text-sm text-muted-foreground">Nothing due in the next 30 days.</p>
          ) : (
            <ul className="flex flex-col divide-y">
              {stats.upcoming.map((u, i) => (
                <li key={i} className="flex items-start justify-between gap-3 py-2">
                  <div className="flex flex-col">
                    <Link href={`/applications/${u.application_id}`} className="text-sm font-medium hover:underline">
                      {u.opportunity_title}
                    </Link>
                    <span className="text-xs text-muted-foreground">
                      {KIND_LABEL[u.kind]}
                      {u.kind === "task" ? `: ${u.label}` : ""} · {formatDate(u.due)}
                    </span>
                  </div>
                  <Badge variant={u.days_left <= 7 ? "warning" : "secondary"}>
                    {u.days_left === 0 ? "Today" : `${u.days_left} day${u.days_left === 1 ? "" : "s"}`}
                  </Badge>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </section>
  );
}

export default function DashboardPage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
      <Suspense fallback={<div className="h-64 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
        <DashboardContent />
      </Suspense>
    </div>
  );
}
