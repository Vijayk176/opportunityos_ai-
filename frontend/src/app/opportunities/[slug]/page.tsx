import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";
import { notFound } from "next/navigation";
import {
  ArrowLeft, Building2, CalendarDays, ExternalLink, FileText, GraduationCap, Info, MapPin, Wallet,
} from "lucide-react";

import { EligibilityLoginPrompt, EligibilityPanel } from "@/components/profile/eligibility-panel";
import { TrackButton } from "@/components/applications/track-button";
import { DocumentAssistant } from "@/components/assistant/document-assistant";
import { SimilarOpportunities } from "@/components/recommendations/similar-opportunities";
import { DeadlineBadge } from "@/components/opportunities/deadline-badge";
import { FUNDING_LABELS, formatDate, locationLabel } from "@/components/opportunities/format";
import { SaveButton } from "@/components/opportunities/save-button";
import { TrustBadges } from "@/components/opportunities/trust-badges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { api, ApiError } from "@/lib/api";
import { cookieHeader, getCurrentUser } from "@/lib/session";
import type { Eligibility, EligibilityRule, KnowledgeDocument, OpportunityDetail } from "@/lib/types";

export const metadata: Metadata = { title: "Opportunity details" };

const SOURCE_LABELS: Record<string, string> = {
  official_webpage: "Official web page",
  official_pdf: "Official PDF",
  announcement: "Announcement",
  other: "Other source",
};

function Paragraphs({ text }: { text: string }) {
  return (
    <div className="flex flex-col gap-3 leading-relaxed">
      {text.split(/\n{2,}/).map((p, i) => (
        <p key={i}>{p}</p>
      ))}
    </div>
  );
}

function RuleItem({ rule }: { rule: EligibilityRule }) {
  return (
    <li className="flex flex-col gap-1.5 rounded-lg border p-3">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant={rule.is_mandatory ? "default" : "secondary"}>{rule.is_mandatory ? "Required" : "Preferred"}</Badge>
        <span className="text-xs uppercase tracking-wide text-muted-foreground">{rule.rule_type.replace("_", " ")}</span>
      </div>
      <p className="text-sm">{rule.description}</p>
      {rule.countries.length > 0 && (
        <p className="text-xs text-muted-foreground">
          {rule.operator === "not_in" ? "Not open to: " : "Countries: "}
          {rule.countries.join(", ")}
        </p>
      )}
      {rule.source_url && (
        <a
          href={rule.source_url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 self-start text-xs text-accent underline-offset-4 hover:underline"
        >
          Source <ExternalLink className="size-3" aria-hidden />
          <span className="sr-only">(opens in a new tab)</span>
        </a>
      )}
    </li>
  );
}

function Detail({
  o,
  isLoggedIn,
  eligibility,
  documents,
}: {
  o: OpportunityDetail;
  isLoggedIn: boolean;
  eligibility: Eligibility | null;
  documents: KnowledgeDocument[];
}) {
  const returnTo = `/opportunities/${o.slug}`;
  return (
    <article className="flex flex-col gap-8">
      <header className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="secondary">{o.category.name}</Badge>
          <DeadlineBadge opportunity={o} />
          <TrustBadges opportunity={o} lastVerifiedAt={o.last_verified_at} />
        </div>
        <h1 className="text-3xl font-semibold tracking-tight text-balance">{o.title}</h1>
        {o.summary && <p className="max-w-3xl text-lg text-muted-foreground">{o.summary}</p>}
        <div className="flex flex-wrap items-start gap-3">
          {o.is_expired ? (
            <Button disabled>This opportunity has closed</Button>
          ) : (
            <Button variant="accent" asChild>
              <a href={o.application_url} target="_blank" rel="noopener noreferrer">
                Apply on official site <ExternalLink aria-hidden />
                <span className="sr-only">(opens in a new tab)</span>
              </a>
            </Button>
          )}
          <TrackButton
            opportunityId={o.id}
            applicationId={o.application_id}
            isLoggedIn={isLoggedIn}
            isExpired={o.is_expired}
            returnTo={returnTo}
          />
          <SaveButton opportunityId={o.id} initialSaved={o.is_saved} isLoggedIn={isLoggedIn} returnTo={returnTo} size="default" />
        </div>
        {o.is_sample_data && (
          <p className="flex items-start gap-2 rounded-lg border border-warning/40 bg-warning/10 p-3 text-sm">
            <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
            This is fictional sample data for demonstrating the platform. Its links point to example.org and it is not a
            real opportunity.
          </p>
        )}
      </header>

      <div className="grid gap-6 lg:grid-cols-[1fr_20rem]">
        <div className="flex flex-col gap-6">
          {eligibility ? <EligibilityPanel result={eligibility} /> : !isLoggedIn && <EligibilityLoginPrompt returnTo={returnTo} />}
          {documents.length > 0 && <DocumentAssistant slug={o.slug} documents={documents} isLoggedIn={isLoggedIn} />}
          <section aria-labelledby="about">
            <h2 id="about" className="mb-3 text-xl font-semibold">About this opportunity</h2>
            <Paragraphs text={o.description} />
          </section>
          {o.benefits_text && (
            <section aria-labelledby="benefits">
              <h2 id="benefits" className="mb-3 text-xl font-semibold">Benefits</h2>
              <Paragraphs text={o.benefits_text} />
            </section>
          )}
          <section aria-labelledby="eligibility">
            <h2 id="eligibility" className="mb-1 text-xl font-semibold">Eligibility requirements</h2>
            <p className="mb-3 text-sm text-muted-foreground">As stated by the provider.</p>
            {o.eligibility_rules.length > 0 ? (
              <ul className="flex flex-col gap-2">
                {o.eligibility_rules.map((rule, i) => (
                  <RuleItem key={i} rule={rule} />
                ))}
              </ul>
            ) : (
              <p className="text-sm">No structured requirements are recorded. Read the official source before applying.</p>
            )}
          </section>
        </div>

        <aside className="flex flex-col gap-4">
          <Card className="gap-3">
            <CardHeader>
              <CardTitle>Key facts</CardTitle>
            </CardHeader>
            <dl className="flex flex-col gap-3 text-sm">
              <div className="flex gap-2">
                <dt><Building2 className="size-4 text-muted-foreground" aria-label="Organization" /></dt>
                <dd>
                  {o.organization_website ? (
                    <a href={o.organization_website} target="_blank" rel="noopener noreferrer" className="hover:underline">
                      {o.organization_name}
                    </a>
                  ) : (
                    o.organization_name
                  )}
                </dd>
              </div>
              <div className="flex gap-2">
                <dt><MapPin className="size-4 text-muted-foreground" aria-label="Location" /></dt>
                <dd>{locationLabel(o)}</dd>
              </div>
              <div className="flex gap-2">
                <dt><Wallet className="size-4 text-muted-foreground" aria-label="Funding" /></dt>
                <dd>{FUNDING_LABELS[o.funding_type]}</dd>
              </div>
              <div className="flex gap-2">
                <dt><CalendarDays className="size-4 text-muted-foreground" aria-label="Deadline" /></dt>
                <dd>
                  {o.is_rolling
                    ? "Rolling (applications reviewed as they arrive)"
                    : o.deadline_at
                      ? `${formatDate(o.deadline_at)}${o.deadline_timezone ? ` (${o.deadline_timezone})` : ""}`
                      : "Not stated"}
                </dd>
              </div>
              {o.degree_levels.length > 0 && (
                <div className="flex gap-2">
                  <dt><GraduationCap className="size-4 text-muted-foreground" aria-label="Degree levels" /></dt>
                  <dd>{o.degree_levels.join(", ")}</dd>
                </div>
              )}
            </dl>
            {o.fields.length > 0 && (
              <div className="flex flex-wrap gap-1.5 border-t pt-3">
                {o.fields.map((f) => (
                  <Badge key={f} variant="outline">{f}</Badge>
                ))}
              </div>
            )}
          </Card>

          <Card className="gap-3">
            <CardHeader>
              <CardTitle>Official sources</CardTitle>
            </CardHeader>
            {o.sources.length > 0 ? (
              <ul className="flex flex-col gap-2 text-sm">
                {o.sources.map((s) => (
                  <li key={s.url} className="flex items-start gap-2">
                    <FileText className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
                    <div className="flex flex-col">
                      <a href={s.url} target="_blank" rel="noopener noreferrer" className="break-all hover:underline">
                        {s.title ?? s.url}
                      </a>
                      <span className="text-xs text-muted-foreground">
                        {SOURCE_LABELS[s.source_type] ?? s.source_type}
                        {s.is_primary ? " · primary" : ""}
                        {s.last_checked_at ? ` · checked ${formatDate(s.last_checked_at)}` : " · not checked yet"}
                      </span>
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">No official source recorded yet.</p>
            )}
          </Card>

          <Suspense fallback={<div className="h-48 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
            <SimilarOpportunities slug={o.slug} />
          </Suspense>
        </aside>
      </div>
    </article>
  );
}

async function DetailContent({ params }: PageProps<"/opportunities/[slug]">) {
  const { slug } = await params;
  let opportunity: OpportunityDetail;
  try {
    opportunity = await api.opportunity(slug, await cookieHeader());
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error; // shown by app/error.tsx with a Retry button
  }
  const user = await getCurrentUser().catch(() => null);
  // The personal check is optional extra information: if it fails to load, the page still works.
  const eligibility = user ? await api.eligibility(slug, await cookieHeader()).catch(() => null) : null;
  // Optional too: without approved PDFs (or if the call fails) the assistant is simply not shown.
  const documents = await api.documents(slug).catch(() => []);
  return <Detail o={opportunity} isLoggedIn={user !== null} eligibility={eligibility} documents={documents} />;
}

export default function OpportunityPage(props: PageProps<"/opportunities/[slug]">) {
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 sm:px-6">
      <Link href="/opportunities" className="inline-flex items-center gap-1 self-start text-sm text-muted-foreground hover:underline">
        <ArrowLeft className="size-4" aria-hidden /> All opportunities
      </Link>
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
        <DetailContent {...props} />
      </Suspense>
    </div>
  );
}
