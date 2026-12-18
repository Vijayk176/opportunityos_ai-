import Link from "next/link";
import { Building2, MapPin, Wallet } from "lucide-react";

import { DeadlineBadge } from "@/components/opportunities/deadline-badge";
import { FUNDING_LABELS, locationLabel } from "@/components/opportunities/format";
import { SaveButton } from "@/components/opportunities/save-button";
import { TrustBadges } from "@/components/opportunities/trust-badges";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import type { OpportunitySummary } from "@/lib/types";

export function OpportunityCard({
  opportunity: o,
  isLoggedIn,
  returnTo,
}: {
  opportunity: OpportunitySummary;
  isLoggedIn: boolean;
  returnTo: string;
}) {
  return (
    <Card className="h-full gap-3" data-testid="opportunity-card">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="secondary">{o.category.name}</Badge>
        <DeadlineBadge opportunity={o} />
      </div>
      <h2 className="text-lg font-semibold leading-snug">
        <Link href={`/opportunities/${o.slug}`} className="hover:underline focus-visible:underline">
          {o.title}
        </Link>
      </h2>
      {o.summary && <p className="line-clamp-3 text-sm text-muted-foreground">{o.summary}</p>}
      <ul className="mt-auto flex flex-col gap-1.5 text-sm text-muted-foreground">
        <li className="flex items-center gap-2">
          <Building2 className="size-4 shrink-0" aria-hidden /> {o.organization_name}
        </li>
        <li className="flex items-center gap-2">
          <MapPin className="size-4 shrink-0" aria-hidden /> {locationLabel(o)}
        </li>
        <li className="flex items-center gap-2">
          <Wallet className="size-4 shrink-0" aria-hidden /> {FUNDING_LABELS[o.funding_type]}
        </li>
      </ul>
      <div className="flex flex-wrap items-center justify-between gap-2 border-t pt-3">
        <div className="flex flex-wrap gap-1.5">
          <TrustBadges opportunity={o} />
        </div>
        <SaveButton opportunityId={o.id} initialSaved={o.is_saved} isLoggedIn={isLoggedIn} returnTo={returnTo} />
      </div>
    </Card>
  );
}
