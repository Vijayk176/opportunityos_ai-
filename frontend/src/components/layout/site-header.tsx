import { Suspense } from "react";

import { Logo } from "@/components/layout/logo";
import { UserNav } from "@/components/layout/user-nav";

/** Only links to pages that already exist (no placeholder buttons). */
export function SiteHeader() {
  return (
    <header className="sticky top-0 z-40 border-b bg-background/80 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-2 px-4 sm:px-6">
        <Logo />
        <nav aria-label="Main navigation" className="flex min-w-0 items-center gap-1">
          <Suspense fallback={<div className="h-8 w-24 animate-pulse rounded-md bg-muted" />}>
            <UserNav />
          </Suspense>
        </nav>
      </div>
    </header>
  );
}
