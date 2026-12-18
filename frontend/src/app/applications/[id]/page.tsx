import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { ArrowLeft, ExternalLink } from "lucide-react";

import { ApplicationWorkspace } from "@/components/applications/application-workspace";
import { DeadlineBadge } from "@/components/opportunities/deadline-badge";
import { api, ApiError } from "@/lib/api";
import { cookieHeader, getCurrentUser } from "@/lib/session";
import type { ApplicationDetail } from "@/lib/types";

export const metadata: Metadata = { title: "Application" };

async function ApplicationContent({ params }: PageProps<"/applications/[id]">) {
  const { id: rawId } = await params;
  const id = Number(rawId);
  if (!Number.isSafeInteger(id) || id <= 0) notFound();
  const user = await getCurrentUser();
  if (!user) redirect(`/login?next=/applications/${id}`);

  let app: ApplicationDetail;
  try {
    app = await api.application(id, await cookieHeader());
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm text-muted-foreground">{app.opportunity.category_name}</span>
          <DeadlineBadge opportunity={app.opportunity} />
        </div>
        <h1 className="text-3xl font-semibold tracking-tight text-balance">{app.opportunity.title}</h1>
        <p className="text-muted-foreground">
          {app.opportunity.organization_name} ·{" "}
          <Link href={`/opportunities/${app.opportunity.slug}`} className="inline-flex items-center gap-1 underline-offset-4 hover:underline">
            View listing <ExternalLink className="size-3" aria-hidden />
          </Link>
        </p>
      </header>
      <ApplicationWorkspace key={app.id} initial={app} />
    </div>
  );
}

export default function ApplicationPage(props: PageProps<"/applications/[id]">) {
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 sm:px-6">
      <Link href="/applications" className="inline-flex items-center gap-1 self-start text-sm text-muted-foreground hover:underline">
        <ArrowLeft className="size-4" aria-hidden /> All applications
      </Link>
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
        <ApplicationContent {...props} />
      </Suspense>
    </div>
  );
}
