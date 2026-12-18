import { Suspense } from "react";
import Link from "next/link";
import { Activity, Compass } from "lucide-react";

import { Logo } from "@/components/layout/logo";
import { UserNav } from "@/components/layout/user-nav";
import { Button } from "@/components/ui/button";

/** Only links to pages that already exist (no placeholder buttons). */
export function SiteHeader() {
  return (
    <header className="sticky top-0 z-40 border-b bg-background/80 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
        <Logo />
        <nav aria-label="Main navigation" className="flex items-center gap-1">
          <Button variant="ghost" size="sm" asChild>
            <Link href="/opportunities">
              <Compass aria-hidden />
              Discover
            </Link>
          </Button>
          <Button variant="ghost" size="sm" asChild className="hidden sm:inline-flex">
            <Link href="/status">
              <Activity aria-hidden />
              Status
            </Link>
          </Button>
          <Suspense fallback={<div className="h-8 w-36 animate-pulse rounded-md bg-muted" />}>
            <UserNav />
          </Suspense>
        </nav>
      </div>
    </header>
  );
}
