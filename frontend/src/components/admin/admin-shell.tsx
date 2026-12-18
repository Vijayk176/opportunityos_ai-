import type { ReactNode } from "react";
import Link from "next/link";
import { redirect } from "next/navigation";
import { BarChart3, FileStack, LayoutGrid, ListChecks, ShieldAlert } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { getCurrentUser } from "@/lib/session";
import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/admin", label: "Overview", icon: LayoutGrid },
  { href: "/admin/opportunities", label: "Listings", icon: ListChecks },
  { href: "/admin/documents", label: "Documents", icon: FileStack },
  { href: "/admin/analytics", label: "Analytics", icon: BarChart3 },
] as const;

/**
 * Wraps every admin page. Hiding links is only convenience: the REAL protection is the API, which answers
 * 403 to anyone who is not an administrator.
 */
export async function AdminShell({ path, active, children }: { path: string; active: string; children: ReactNode }) {
  const user = await getCurrentUser();
  if (!user) redirect(`/login?next=${encodeURIComponent(path)}`);
  if (user.role !== "admin") {
    return (
      <Card className="items-start">
        <ShieldAlert className="size-8 text-destructive" aria-hidden />
        <CardHeader>
          <CardTitle>Administrator access required</CardTitle>
          <CardDescription>Your account does not have permission to view this page.</CardDescription>
        </CardHeader>
        <Button asChild variant="outline">
          <Link href="/dashboard">Back to dashboard</Link>
        </Button>
      </Card>
    );
  }
  return (
    <div className="flex flex-col gap-6">
      <nav aria-label="Admin sections" className="flex flex-wrap gap-1 border-b pb-3">
        {LINKS.map(({ href, label, icon: Icon }) => (
          <Button
            key={href}
            variant="ghost"
            size="sm"
            asChild
            className={cn(active === href && "bg-muted font-semibold")}
          >
            <Link href={href} aria-current={active === href ? "page" : undefined}>
              <Icon aria-hidden /> {label}
            </Link>
          </Button>
        ))}
      </nav>
      {children}
    </div>
  );
}

export function AdminPageFrame({ children }: { children: ReactNode }) {
  return <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">{children}</div>;
}
