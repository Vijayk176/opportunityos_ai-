import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";
import { redirect } from "next/navigation";
import { ClipboardList, ListChecks } from "lucide-react";

import { StatusBadge } from "@/components/applications/status-badge";
import { STATUS_LABELS, STATUS_ORDER } from "@/components/applications/status";
import { DeadlineBadge } from "@/components/opportunities/deadline-badge";
import { formatDate } from "@/components/opportunities/format";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { api } from "@/lib/api";
import { cookieHeader, getCurrentUser } from "@/lib/session";
import type { ApplicationStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

export const metadata: Metadata = { title: "My applications" };

function isStatus(value: unknown): value is ApplicationStatus {
  return typeof value === "string" && (STATUS_ORDER as string[]).includes(value);
}

async function ApplicationsContent({ searchParams }: PageProps<"/applications">) {
  const user = await getCurrentUser();
  if (!user) redirect("/login?next=/applications");
  const { status: raw } = await searchParams;
  const status = isStatus(raw) ? raw : undefined;
  const cookies = await cookieHeader();
  const [applications, stats] = await Promise.all([api.applications(cookies, status), api.applicationStats(cookies)]);

  return (
    <div className="flex flex-col gap-6">
      <nav aria-label="Filter by stage" className="flex flex-wrap gap-2">
        <Link
          href="/applications"
          aria-current={!status ? "page" : undefined}
          className={cn("rounded-full border px-3 py-1 text-sm", !status ? "bg-primary text-primary-foreground" : "hover:bg-secondary")}
        >
          All ({stats.total})
        </Link>
        {stats.by_status
          .filter((s) => s.count > 0 || s.status === status)
          .map((s) => (
            <Link
              key={s.status}
              href={`/applications?status=${s.status}`}
              aria-current={status === s.status ? "page" : undefined}
              className={cn(
                "rounded-full border px-3 py-1 text-sm",
                status === s.status ? "bg-primary text-primary-foreground" : "hover:bg-secondary",
              )}
            >
              {STATUS_LABELS[s.status]} ({s.count})
            </Link>
          ))}
      </nav>

      {applications.length === 0 ? (
        <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed p-10 text-center">
          <ClipboardList className="size-8 text-muted-foreground" aria-hidden />
          <p className="font-medium">{status ? "No applications at this stage" : "You are not tracking any applications yet"}</p>
          <p className="max-w-md text-sm text-muted-foreground">
            Open any opportunity and press <strong>Track application</strong> to plan it here.
          </p>
          <Button asChild>
            <Link href="/opportunities">Discover opportunities</Link>
          </Button>
        </div>
      ) : (
        <ul className="flex flex-col gap-3">
          {applications.map((a) => (
            <li key={a.id}>
              <Card className="gap-2 p-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex flex-col gap-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={a.status} />
                    <DeadlineBadge opportunity={a.opportunity} />
                  </div>
                  <Link href={`/applications/${a.id}`} className="font-semibold hover:underline">
                    {a.opportunity.title}
                  </Link>
                  <p className="text-sm text-muted-foreground">
                    {a.opportunity.organization_name}
                    {a.personal_deadline ? ` · your target ${formatDate(a.personal_deadline)}` : ""}
                  </p>
                </div>
                <div className="flex items-center gap-4">
                  <span className="flex items-center gap-1.5 text-sm text-muted-foreground">
                    <ListChecks className="size-4" aria-hidden /> {a.tasks_done}/{a.tasks_total}
                  </span>
                  <Button variant="outline" size="sm" asChild>
                    <Link href={`/applications/${a.id}`}>Open</Link>
                  </Button>
                </div>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function ApplicationsPage(props: PageProps<"/applications">) {
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 sm:px-6">
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-semibold tracking-tight">My applications</h1>
        <p className="text-muted-foreground">Every opportunity you are working on, with its stage, checklist and deadlines.</p>
      </div>
      <Suspense fallback={<div className="h-64 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
        <ApplicationsContent {...props} />
      </Suspense>
    </div>
  );
}
