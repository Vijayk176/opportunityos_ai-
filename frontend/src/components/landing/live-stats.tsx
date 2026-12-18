import { connection } from "next/server";
import { AlertTriangle, CalendarClock, Globe2, Layers, Wallet } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { api, ApiError } from "@/lib/api";
import type { PublicStats } from "@/lib/types";

/** Server Component: numbers come straight from PostgreSQL through the API on every request. */
async function loadStats(): Promise<{ stats: PublicStats } | { error: string }> {
  try {
    return { stats: await api.publicStats() };
  } catch (error) {
    return { error: error instanceof ApiError ? error.message : "Unexpected error." };
  }
}

/** Server Component: numbers come straight from PostgreSQL through the API on every request. */
export async function LiveStats() {
  await connection(); // render at request time, never at build time
  const result = await loadStats();

  if ("error" in result) {
    return (
      <Card className="flex-row items-start gap-3 border-warning/50">
        <AlertTriangle className="mt-0.5 size-5 shrink-0 text-warning" aria-hidden />
        <div>
          <p className="font-medium">Live statistics are unavailable</p>
          <p className="text-sm text-muted-foreground">
            {result.error} Start the backend with <code className="font-mono">uvicorn app.main:app --reload</code>{" "}
            and refresh.
          </p>
        </div>
      </Card>
    );
  }

  const { stats } = result;
  const items = [
    { label: "Open opportunities", value: stats.open_opportunities, icon: CalendarClock },
    { label: "Fully funded & open", value: stats.fully_funded_open, icon: Wallet },
    { label: "Categories", value: stats.categories, icon: Layers },
    { label: "Countries", value: stats.countries, icon: Globe2 },
  ];
  return (
    <div className="flex flex-col gap-4">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {items.map(({ label, value, icon: Icon }) => (
          <Card key={label} className="gap-2">
            <Icon className="size-5 text-accent" aria-hidden />
            <p className="text-3xl font-semibold tabular-nums">{value}</p>
            <p className="text-sm text-muted-foreground">{label}</p>
          </Card>
        ))}
      </div>
      {stats.sample_data_only && (
        <p className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
          <Badge variant="warning">Sample data</Badge>
          All current listings are fictional demo records. Real opportunities are added by administrators from
          official sources.
        </p>
      )}
    </div>
  );
}

export function LiveStatsSkeleton() {
  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4" aria-busy="true" aria-label="Loading statistics">
      {Array.from({ length: 4 }).map((_, i) => (
        <Card key={i} className="h-[124px] animate-pulse bg-muted" />
      ))}
    </div>
  );
}
