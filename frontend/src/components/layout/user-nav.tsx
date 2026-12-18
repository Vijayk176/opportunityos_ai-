import Link from "next/link";
import {
  Activity, Bookmark, ClipboardList, Compass, LayoutDashboard, ShieldCheck, Sparkles, UserRound,
} from "lucide-react";

import { LogoutButton } from "@/components/auth/logout-button";
import { MobileMenu } from "@/components/layout/mobile-menu";
import { NotificationBell } from "@/components/notifications/notification-bell";
import { Button } from "@/components/ui/button";
import { getCurrentUser } from "@/lib/session";

/**
 * Header navigation. Depends on the session, so it is rendered per request inside <Suspense>.
 * From the lg breakpoint up every link is shown inline; below it the same links move into a menu,
 * so every page stays reachable on a phone.
 */
export async function UserNav() {
  let user = null;
  try {
    user = await getCurrentUser();
  } catch {
    user = null; // API down: show the logged-out header instead of crashing every page
  }

  // compact = the inline header between lg and xl: icons only, labels kept for screen readers and tooltips.
  const item = (href: string, Icon: typeof Compass, label: string, compact: boolean) => (
    <Button key={href} variant="ghost" size="sm" asChild>
      <Link href={href} title={label}>
        <Icon aria-hidden />
        <span className={compact ? "sr-only xl:not-sr-only" : undefined}>{label}</span>
      </Link>
    </Button>
  );
  const links = (compact: boolean) => [
    item("/opportunities", Compass, "Discover", compact),
    ...(user
      ? [
          item("/recommendations", Sparkles, "For you", compact),
          item("/applications", ClipboardList, "Applications", compact),
          item("/saved", Bookmark, "Saved", compact),
          item("/dashboard", LayoutDashboard, "Dashboard", compact),
          item("/profile", UserRound, "Profile", compact),
        ]
      : []),
    ...(user?.role === "admin" ? [item("/admin", ShieldCheck, "Admin", compact)] : []),
  ];
  const status = (compact: boolean) => item("/status", Activity, "Status", compact);

  if (!user) {
    return (
      <>
        <div className="hidden items-center gap-1 lg:flex">
          {links(false)}
          {status(false)}
        </div>
        <Button variant="ghost" size="sm" asChild>
          <Link href="/login">Log in</Link>
        </Button>
        <Button size="sm" asChild className="hidden sm:inline-flex">
          <Link href="/register">Sign up</Link>
        </Button>
        <MobileMenu>
          {links(false)}
          {status(false)}
          <Button size="sm" asChild>
            <Link href="/register">Sign up</Link>
          </Button>
        </MobileMenu>
      </>
    );
  }
  return (
    <>
      <div className="hidden items-center gap-1 lg:flex">{links(true)}</div>
      <NotificationBell />
      <div className="hidden lg:block">
        <LogoutButton />
      </div>
      <MobileMenu>
        {links(false)}
        {status(false)}
        <LogoutButton />
      </MobileMenu>
    </>
  );
}
