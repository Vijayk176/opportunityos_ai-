import { Suspense } from "react";

import { Features } from "@/components/landing/features";
import { Hero } from "@/components/landing/hero";
import { HowItWorks } from "@/components/landing/how-it-works";
import { LiveStats, LiveStatsSkeleton } from "@/components/landing/live-stats";

export default function HomePage() {
  return (
    <>
      <Hero />
      <section className="mx-auto max-w-6xl px-4 py-12 sm:px-6" aria-labelledby="live-stats-heading">
        <h2 id="live-stats-heading" className="mb-4 text-sm font-medium uppercase tracking-wider text-muted-foreground">
          Live from the database
        </h2>
        {/* The skeleton shows instantly; real numbers stream in when the API answers */}
        <Suspense fallback={<LiveStatsSkeleton />}>
          <LiveStats />
        </Suspense>
      </section>
      <HowItWorks />
      <Features />
    </>
  );
}
