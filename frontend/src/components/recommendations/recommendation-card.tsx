import Link from "next/link";
import { Building2, MapPin, Wallet } from "lucide-react";

import { DeadlineBadge } from "@/components/opportunities/deadline-badge";
import { FUNDING_LABELS, locationLabel } from "@/components/opportunities/format";
import { TrustBadges } from "@/components/opportunities/trust-badges";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import type { Recommendation, ScoreParts } from "@/lib/types";

const PART_LABELS: Record<keyof ScoreParts, string> = {
  semantic: "Meaning match (AI model)",
  keyword: "Shared words",
  category: "Preferred type",
  country: "Preferred country",
  funding: "Preferred funding",
};

const pct = (n: number) => `${Math.round(n * 100)}%`;

/** The exact arithmetic behind the score, so a student (or examiner) can check it by hand. */
function ScoreBreakdown({ item, weights }: { item: Recommendation; weights: ScoreParts }) {
  const parts = Object.keys(PART_LABELS) as (keyof ScoreParts)[];
  const subtotal = parts.reduce((sum, k) => sum + item.score_parts[k] * weights[k], 0);
  return (
    <details className="text-sm">
      <summary className="cursor-pointer text-muted-foreground hover:text-foreground">How this score was calculated</summary>
      <table className="mt-2 w-full text-left text-xs tabular-nums">
        <thead className="text-muted-foreground">
          <tr>
            <th scope="col" className="py-1 font-medium">Signal</th>
            <th scope="col" className="py-1 text-right font-medium">Value</th>
            <th scope="col" className="py-1 text-right font-medium">Weight</th>
            <th scope="col" className="py-1 text-right font-medium">Points</th>
          </tr>
        </thead>
        <tbody>
          {parts.map((k) => (
            <tr key={k} className="border-t">
              <th scope="row" className="py-1 font-normal">{PART_LABELS[k]}</th>
              <td className="py-1 text-right">{item.score_parts[k].toFixed(2)}</td>
              <td className="py-1 text-right">{pct(weights[k])}</td>
              <td className="py-1 text-right">{(item.score_parts[k] * weights[k]).toFixed(3)}</td>
            </tr>
          ))}
          {item.eligibility === "possibly_eligible" && (
            <tr className="border-t">
              <th scope="row" className="py-1 font-normal">Some requirements unknown</th>
              <td colSpan={3} className="py-1 text-right">
                {subtotal.toFixed(3)} × 0.85
              </td>
            </tr>
          )}
          <tr className="border-t font-medium">
            <th scope="row" className="py-1">Score</th>
            <td colSpan={3} className="py-1 text-right">{item.score.toFixed(3)}</td>
          </tr>
        </tbody>
      </table>
    </details>
  );
}

export function RecommendationCard({ item, weights }: { item: Recommendation; weights: ScoreParts }) {
  return (
    <Card className="gap-3" data-testid="recommendation-card">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="secondary">{item.category.name}</Badge>
        <DeadlineBadge opportunity={item} />
        {item.eligibility === "eligible" ? (
          <Badge variant="success">You meet the requirements</Badge>
        ) : (
          <Badge variant="warning">Possibly eligible</Badge>
        )}
        <TrustBadges opportunity={item} />
      </div>
      <h2 className="text-lg font-semibold leading-snug">
        <Link href={`/opportunities/${item.slug}`} className="hover:underline focus-visible:underline">
          {item.title}
        </Link>
      </h2>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted-foreground">
        <li className="flex items-center gap-1.5"><Building2 className="size-4" aria-hidden /> {item.organization_name}</li>
        <li className="flex items-center gap-1.5"><MapPin className="size-4" aria-hidden /> {locationLabel(item)}</li>
        <li className="flex items-center gap-1.5"><Wallet className="size-4" aria-hidden /> {FUNDING_LABELS[item.funding_type]}</li>
      </ul>
      <div>
        <p className="mb-1 text-sm font-medium">Why it is recommended</p>
        <ul className="list-disc space-y-0.5 pl-5 text-sm">
          {item.reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      </div>
      <ScoreBreakdown item={item} weights={weights} />
    </Card>
  );
}
