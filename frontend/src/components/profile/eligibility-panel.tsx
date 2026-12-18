import Link from "next/link";
import { CheckCircle2, CircleHelp, ExternalLink, ListChecks, XCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { Eligibility, EligibilityStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

const STATUS: Record<EligibilityStatus, { label: string; icon: typeof CheckCircle2; className: string }> = {
  satisfied: { label: "Met", icon: CheckCircle2, className: "text-success" },
  failed: { label: "Not met", icon: XCircle, className: "text-destructive" },
  unknown: { label: "Unknown", icon: CircleHelp, className: "text-muted-foreground" },
};

const VERDICT = {
  eligible: { title: "You appear eligible", variant: "success" as const, box: "border-success/40 bg-success/5" },
  possibly_eligible: { title: "Possibly eligible", variant: "warning" as const, box: "border-warning/50 bg-warning/10" },
  not_eligible: { title: "Not eligible", variant: "destructive" as const, box: "border-destructive/40 bg-destructive/5" },
};

export function EligibilityLoginPrompt({ returnTo }: { returnTo: string }) {
  return (
    <Card className="gap-3">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <ListChecks className="size-5 text-accent" aria-hidden /> Check your eligibility
        </CardTitle>
        <CardDescription>Log in to compare every requirement with your profile, one by one.</CardDescription>
      </CardHeader>
      <Button variant="outline" asChild className="self-start">
        <Link href={`/login?next=${encodeURIComponent(returnTo)}`}>Log in to check</Link>
      </Button>
    </Card>
  );
}

/** Rule-by-rule result from the eligibility engine. Met, not met and unknown are always shown separately. */
export function EligibilityPanel({ result }: { result: Eligibility }) {
  const verdict = VERDICT[result.verdict];
  return (
    <section aria-labelledby="my-eligibility" className={cn("flex flex-col gap-4 rounded-xl border p-5", verdict.box)}>
      <div className="flex flex-col gap-1">
        <h2 id="my-eligibility" className="flex flex-wrap items-center gap-2 text-xl font-semibold">
          {verdict.title}
          <Badge variant={verdict.variant}>
            {result.counts.satisfied} met · {result.counts.failed} not met · {result.counts.unknown} unknown
          </Badge>
        </h2>
        <p className="text-sm">{result.summary}</p>
        <p className="text-xs text-muted-foreground">
          Checked with fixed rules against your profile. AI similarity is never used to decide eligibility.
        </p>
      </div>
      <ul className="flex flex-col gap-2">
        {result.checks.map((c) => {
          const s = STATUS[c.status];
          const Icon = s.icon;
          return (
            <li key={c.key} className="flex gap-3 rounded-lg border bg-card p-3">
              <Icon className={cn("mt-0.5 size-5 shrink-0", s.className)} aria-hidden />
              <div className="flex flex-1 flex-col gap-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-medium">{c.label}</span>
                  <span className={cn("text-xs font-medium", s.className)}>{s.label}</span>
                  {!c.is_mandatory && <Badge variant="outline">Optional</Badge>}
                </div>
                <p className="text-sm text-muted-foreground">{c.requirement}</p>
                <p className="text-sm">{c.explanation}</p>
                {c.source_url && (
                  <a
                    href={c.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 self-start text-xs text-accent underline-offset-4 hover:underline"
                  >
                    Source <ExternalLink className="size-3" aria-hidden />
                    <span className="sr-only">(opens in a new tab)</span>
                  </a>
                )}
              </div>
            </li>
          );
        })}
      </ul>
      {result.missing_profile_fields.length > 0 && (
        <p className="text-sm">
          Your profile is missing: {result.missing_profile_fields.join(", ")}.{" "}
          <Link href="/profile" className="font-medium underline underline-offset-4">
            Complete your profile
          </Link>{" "}
          to turn unknowns into answers.
        </p>
      )}
    </section>
  );
}
