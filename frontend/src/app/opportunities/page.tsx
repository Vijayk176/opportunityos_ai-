import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";
import { SearchX } from "lucide-react";

import { FilterBar } from "@/components/opportunities/filter-bar";
import { OpportunityCard } from "@/components/opportunities/opportunity-card";
import { Pagination } from "@/components/opportunities/pagination";
import { discoverHref, parseDiscoverParams, toApiQuery } from "@/components/opportunities/search-params";
import { Button } from "@/components/ui/button";
import { api, ApiError } from "@/lib/api";
import { cookieHeader, getCurrentUser } from "@/lib/session";

export const metadata: Metadata = {
  title: "Discover opportunities",
  description: "Search scholarships, internships, fellowships and more by category, country, funding and deadline.",
};

async function loadDiscover(raw: Record<string, string | string[] | undefined>) {
  const params = parseDiscoverParams(raw);
  try {
    const [options, results, user] = await Promise.all([
      api.filterOptions(),
      api.searchOpportunities(toApiQuery(params), await cookieHeader()),
      getCurrentUser().catch(() => null),
    ]);
    return { ok: true as const, params, options, results, user };
  } catch (error) {
    const message = error instanceof ApiError ? error.message : "Something went wrong while loading opportunities.";
    return { ok: false as const, message };
  }
}

async function DiscoverResults({ searchParams }: PageProps<"/opportunities">) {
  const data = await loadDiscover(await searchParams);
  if (!data.ok) {
    return (
      <div role="alert" className="rounded-xl border border-destructive/40 bg-destructive/5 p-6 text-sm">
        <p className="font-medium">Opportunities could not be loaded.</p>
        <p className="text-muted-foreground">{data.message} Check that the backend is running, then refresh.</p>
      </div>
    );
  }

  const { params, options, results, user } = data;
  const returnTo = discoverHref(params);
  const first = (results.page - 1) * results.page_size + 1;
  const last = first + results.items.length - 1;

  return (
    <div className="flex flex-col gap-6">
      <FilterBar options={options} params={params} />

      <p className="text-sm text-muted-foreground" aria-live="polite">
        {results.total === 0
          ? "No opportunities match these filters."
          : results.items.length === 0
            ? `This page is empty. There are ${results.total} results in total.`
            : `Showing ${first}–${last} of ${results.total} ${results.total === 1 ? "opportunity" : "opportunities"}`}
      </p>

      {results.items.length > 0 ? (
        <ul className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {results.items.map((o) => (
            <li key={o.id}>
              <OpportunityCard opportunity={o} isLoggedIn={user !== null} returnTo={returnTo} />
            </li>
          ))}
        </ul>
      ) : (
        <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed p-10 text-center">
          <SearchX className="size-8 text-muted-foreground" aria-hidden />
          <p className="font-medium">Nothing found</p>
          <p className="max-w-md text-sm text-muted-foreground">
            Try fewer keywords, remove a filter, or include closed opportunities.
          </p>
          <Button variant="outline" size="sm" asChild>
            <Link href="/opportunities">Clear all filters</Link>
          </Button>
        </div>
      )}

      <Pagination page={results.page} pages={results.pages} params={params} />
    </div>
  );
}

export default function OpportunitiesPage(props: PageProps<"/opportunities">) {
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 sm:px-6">
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-semibold tracking-tight">Discover opportunities</h1>
        <p className="max-w-2xl text-muted-foreground">
          Scholarships, internships, fellowships, exchanges and competitions. Closed listings are hidden unless you
          ask for them, and every listing shows whether it has been verified.
        </p>
      </div>
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
        <DiscoverResults {...props} />
      </Suspense>
    </div>
  );
}
