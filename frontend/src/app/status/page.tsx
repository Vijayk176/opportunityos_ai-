import type { Metadata } from "next";
import { Suspense } from "react";
import { connection } from "next/server";
import { CheckCircle2, Database, Server, XCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { HealthResponse } from "@/lib/types";

export const metadata: Metadata = { title: "System status" };

async function loadHealth(): Promise<HealthResponse | null> {
  try {
    return await api.health();
  } catch {
    return null; // API not reachable
  }
}

function Row({ ok, label, detail }: { ok: boolean; label: string; detail: string }) {
  return (
    <div className="flex items-center justify-between gap-4 border-b py-3 last:border-b-0">
      <div className="flex items-center gap-3">
        {ok ? (
          <CheckCircle2 className="size-5 text-success" aria-hidden />
        ) : (
          <XCircle className="size-5 text-destructive" aria-hidden />
        )}
        <span className="font-medium">{label}</span>
      </div>
      <span className="text-right text-sm text-muted-foreground">{detail}</span>
    </div>
  );
}

async function StatusCard() {
  await connection();
  const health = await loadHealth();
  const apiOk = health !== null;
  const dbOk = health?.database === "connected";
  const vectorOk = Boolean(health?.pgvector_version);

  return (
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle className="text-xl">System status</CardTitle>
            {apiOk && dbOk ? <Badge variant="success">All systems working</Badge> : <Badge variant="destructive">Problem detected</Badge>}
          </div>
          <CardDescription>Checked live when this page loaded. Refresh to check again.</CardDescription>
        </CardHeader>
        <div>
          <Row ok={apiOk} label="FastAPI backend" detail={apiOk ? "Responding" : "Not reachable on the configured API URL"} />
          <Row ok={dbOk} label="PostgreSQL" detail={health?.postgres_version ?? "Unknown"} />
          <Row ok={vectorOk} label="pgvector extension" detail={health?.pgvector_version ? `v${health.pgvector_version}` : "Not installed"} />
        </div>
        <p className="flex items-center gap-2 text-xs text-muted-foreground">
          <Server className="size-3.5" aria-hidden /> Next.js →
          <Database className="size-3.5" aria-hidden /> FastAPI → PostgreSQL
        </p>
      </Card>
  );
}

export default function StatusPage() {
  return (
    <div className="mx-auto max-w-2xl px-4 py-16 sm:px-6">
      <Suspense fallback={<Card className="h-64 animate-pulse bg-muted" aria-busy="true" aria-label="Checking status" />}>
        <StatusCard />
      </Suspense>
    </div>
  );
}
