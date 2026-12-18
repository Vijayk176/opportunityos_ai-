import Link from "next/link";
import { ShieldCheck, Sparkles } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export function Hero() {
  return (
    <section className="relative overflow-hidden border-b">
      {/* Decorative background: soft teal glow + grid */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 -z-10 bg-[radial-gradient(60%_50%_at_70%_0%,color-mix(in_oklch,var(--accent)_22%,transparent),transparent)]"
      />
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 -z-10 bg-[linear-gradient(to_right,var(--border)_1px,transparent_1px),linear-gradient(to_bottom,var(--border)_1px,transparent_1px)] bg-[size:48px_48px] opacity-40 [mask-image:radial-gradient(ellipse_at_top,black,transparent_70%)]"
      />
      <div className="mx-auto flex max-w-6xl flex-col items-start gap-6 px-4 py-20 sm:px-6 sm:py-28">
        <Badge variant="accent">
          <Sparkles aria-hidden /> Explainable AI for student opportunities
        </Badge>
        <h1 className="max-w-3xl text-4xl font-semibold tracking-tight text-balance sm:text-5xl lg:text-6xl">
          Find the opportunities you actually qualify for.
        </h1>
        <p className="max-w-2xl text-lg text-pretty text-muted-foreground">
          OpportunityOS AI brings scholarships, internships, fellowships, exchanges and research programs into
          one place, checks eligibility rule by rule, and tracks every application to the deadline.
        </p>
        <div className="flex flex-wrap gap-3">
          <Button size="lg" asChild>
            <Link href="/register">Create a free student account</Link>
          </Button>
          <Button size="lg" variant="outline" asChild>
            <Link href="/opportunities">Browse opportunities</Link>
          </Button>
        </div>
        <p className="flex items-center gap-2 text-sm text-muted-foreground">
          <ShieldCheck className="size-4 text-success" aria-hidden />
          Hard eligibility rules are never overridden by AI similarity scores.
        </p>
      </div>
    </section>
  );
}
