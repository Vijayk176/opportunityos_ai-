import Link from "next/link";

export function SiteFooter() {
  return (
    <footer className="border-t">
      <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-8 text-sm text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <p>OpportunityOS AI · Next.js · FastAPI · PostgreSQL + pgvector · RAG · Hybrid AI recommendations</p>
        <p>
          Always confirm eligibility and deadlines on the official source.{" "}
          <Link href="/status" className="underline underline-offset-4 hover:text-foreground">
            System status
          </Link>
        </p>
      </div>
    </footer>
  );
}
