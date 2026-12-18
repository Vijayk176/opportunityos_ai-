import Link from "next/link";
import { Search, SlidersHorizontal } from "lucide-react";

import { FUNDING_LABELS } from "@/components/opportunities/format";
import type { DiscoverParams } from "@/components/opportunities/search-params";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import type { FilterOptions, FundingType } from "@/lib/types";

/**
 * A plain GET form: submitting it simply changes the URL (?q=...&country=...).
 * That means filters work without JavaScript, can be bookmarked, and the Back button works.
 */
export function FilterBar({ options, params }: { options: FilterOptions; params: DiscoverParams }) {
  return (
    <form method="get" action="/opportunities" role="search" aria-label="Search opportunities" className="flex flex-col gap-4 rounded-xl border bg-card p-4 shadow-sm sm:p-5">
      <div className="flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <Label htmlFor="q" className="sr-only">
            Keywords
          </Label>
          <Search aria-hidden className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            id="q"
            name="q"
            type="search"
            defaultValue={params.q ?? ""}
            placeholder="Try: machine learning, Germany, internship"
            maxLength={200}
            className="pl-9"
          />
        </div>
        <Button type="submit">
          <SlidersHorizontal aria-hidden /> Apply filters
        </Button>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="category">Category</Label>
          <NativeSelect id="category" name="category" defaultValue={params.category ?? ""}>
            <option value="">All categories</option>
            {options.categories.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label} ({o.count})
              </option>
            ))}
          </NativeSelect>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="country">Country</Label>
          <NativeSelect id="country" name="country" defaultValue={params.country ?? ""}>
            <option value="">All countries</option>
            {options.countries.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label} ({o.count})
              </option>
            ))}
          </NativeSelect>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="funding">Funding</Label>
          <NativeSelect id="funding" name="funding" defaultValue={params.funding ?? ""}>
            <option value="">Any funding</option>
            {options.funding_types.map((o) => (
              <option key={o.value} value={o.value}>
                {FUNDING_LABELS[o.value as FundingType] ?? o.label} ({o.count})
              </option>
            ))}
          </NativeSelect>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="degree">Degree level</Label>
          <NativeSelect id="degree" name="degree" defaultValue={params.degree ?? ""}>
            <option value="">Any level</option>
            {options.degree_levels.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label} ({o.count})
              </option>
            ))}
          </NativeSelect>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="sort">Sort by</Label>
          <NativeSelect id="sort" name="sort" defaultValue={params.sort ?? "relevance"}>
            <option value="relevance">Best match</option>
            <option value="deadline">Deadline (soonest)</option>
            <option value="newest">Newest</option>
          </NativeSelect>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
        <label className="flex cursor-pointer items-center gap-2">
          <input
            type="checkbox"
            name="include_expired"
            value="true"
            defaultChecked={params.include_expired === "true"}
            className="size-4 accent-[var(--accent)]"
          />
          Show closed opportunities too
        </label>
        <Link href="/opportunities" className="text-muted-foreground underline-offset-4 hover:underline">
          Clear all filters
        </Link>
      </div>
    </form>
  );
}
