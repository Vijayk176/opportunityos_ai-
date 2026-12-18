import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";
import { redirect } from "next/navigation";
import { EyeOff, Info, Sparkles } from "lucide-react";

import { RecommendationCard } from "@/components/recommendations/recommendation-card";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, ApiError } from "@/lib/api";
import { cookieHeader, getCurrentUser } from "@/lib/session";
import type { Recommendations } from "@/lib/types";

export const metadata: Metadata = { title: "Recommended for you" };

function EmptyProfile() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Tell us what you are looking for</CardTitle>
        <CardDescription>
          Recommendations come from your interests and preferences. Add a sentence about your interests and pick a few
          countries or opportunity types on your profile, then come back.
        </CardDescription>
      </CardHeader>
      <Button asChild className="self-start">
        <Link href="/profile">Complete my profile</Link>
      </Button>
    </Card>
  );
}

async function RecommendationsContent() {
  const user = await getCurrentUser();
  if (!user) redirect("/login?next=/recommendations");

  let data: Recommendations;
  try {
    data = await api.recommendations(await cookieHeader(), 20);
  } catch (error) {
    if (error instanceof ApiError && error.status === 503) {
      return (
        <Card role="alert">
          <CardHeader>
            <CardTitle>The AI model is not available</CardTitle>
            <CardDescription>{error.message}</CardDescription>
          </CardHeader>
        </Card>
      );
    }
    throw error;
  }

  if (!data.has_preferences) return <EmptyProfile />;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2 rounded-lg border bg-muted/40 p-4 text-sm">
        <p className="flex items-start gap-2">
          <Info className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
          <span>
            Ranked by meaning (a local AI model compares your interests with each listing), shared words and your
            preferences. Listings whose requirements you clearly do not meet are never recommended, however similar
            they are.
          </span>
        </p>
        {data.hidden_not_eligible > 0 && (
          <p className="flex items-start gap-2">
            <EyeOff className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
            <span>
              {data.hidden_not_eligible} matching listing{data.hidden_not_eligible === 1 ? " was" : "s were"} hidden
              because your profile fails a required rule.
            </span>
          </p>
        )}
        {!data.uses_semantic_model && (
          <p className="flex items-start gap-2">
            <Sparkles className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
            <span>
              Add your interests on your <Link href="/profile" className="underline">profile</Link> to turn on
              meaning-based matching. Right now only your preferences are used.
            </span>
          </p>
        )}
        <p className="text-xs text-muted-foreground">Model: {data.model}</p>
      </div>

      {data.items.length === 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>No open listings match yet</CardTitle>
            <CardDescription>Try adding more countries or opportunity types on your profile.</CardDescription>
          </CardHeader>
        </Card>
      ) : (
        <ol className="flex flex-col gap-4">
          {data.items.map((item) => (
            <li key={item.id}>
              <RecommendationCard item={item} weights={data.weights} />
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

export default function RecommendationsPage() {
  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6 px-4 py-10 sm:px-6">
      <div>
        <h1 className="flex items-center gap-2 text-3xl font-semibold tracking-tight">
          <Sparkles className="size-7 text-accent" aria-hidden /> Recommended for you
        </h1>
        <p className="mt-1 text-muted-foreground">Every suggestion shows why it was chosen and how its score was calculated.</p>
      </div>
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
        <RecommendationsContent />
      </Suspense>
    </div>
  );
}
