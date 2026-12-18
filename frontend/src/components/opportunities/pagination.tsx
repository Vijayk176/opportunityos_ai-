import Link from "next/link";
import { ChevronLeft, ChevronRight } from "lucide-react";

import { discoverHref, type DiscoverParams } from "@/components/opportunities/search-params";
import { Button } from "@/components/ui/button";

export function Pagination({ page, pages, params }: { page: number; pages: number; params: DiscoverParams }) {
  if (pages <= 1) return null;
  return (
    <nav aria-label="Pagination" className="flex items-center justify-center gap-3">
      {page > 1 ? (
        <Button variant="outline" size="sm" asChild>
          <Link href={discoverHref(params, { page: String(page - 1) })} rel="prev">
            <ChevronLeft aria-hidden /> Previous
          </Link>
        </Button>
      ) : (
        <Button variant="outline" size="sm" disabled>
          <ChevronLeft aria-hidden /> Previous
        </Button>
      )}
      <span className="text-sm text-muted-foreground" aria-current="page">
        Page {page} of {pages}
      </span>
      {page < pages ? (
        <Button variant="outline" size="sm" asChild>
          <Link href={discoverHref(params, { page: String(page + 1) })} rel="next">
            Next <ChevronRight aria-hidden />
          </Link>
        </Button>
      ) : (
        <Button variant="outline" size="sm" disabled>
          Next <ChevronRight aria-hidden />
        </Button>
      )}
    </nav>
  );
}
