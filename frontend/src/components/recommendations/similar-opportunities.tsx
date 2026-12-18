import Link from "next/link";
import { Sparkles } from "lucide-react";

import { FUNDING_LABELS, formatDate } from "@/components/opportunities/format";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";

/** Nearest open listings by meaning (pgvector). Optional extra: if the API call fails, nothing is shown. */
export async function SimilarOpportunities({ slug }: { slug: string }) {
  const items = await api.similar(slug).catch(() => null);
  if (!items || items.length === 0) return null;
  return (
    <Card className="gap-3">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Sparkles className="size-4 text-accent" aria-hidden /> Similar opportunities
        </CardTitle>
        <CardDescription>Closest in meaning, found with vector search.</CardDescription>
      </CardHeader>
      <ul className="flex flex-col divide-y text-sm">
        {items.map((s) => (
          <li key={s.id} className="flex flex-col gap-0.5 py-2">
            <Link href={`/opportunities/${s.slug}`} className="font-medium hover:underline">
              {s.title}
            </Link>
            <span className="text-xs text-muted-foreground">
              {s.category_name} · {FUNDING_LABELS[s.funding_type]} ·{" "}
              {s.is_rolling ? "Rolling" : s.deadline_at ? `Closes ${formatDate(s.deadline_at)}` : "No deadline stated"}
            </span>
            <span className="text-xs text-muted-foreground tabular-nums">Similarity {s.similarity.toFixed(2)}</span>
          </li>
        ))}
      </ul>
    </Card>
  );
}
