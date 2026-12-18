import Link from "next/link";
import { Bookmark, ClipboardList, LayoutDashboard, ShieldCheck, Sparkles, UserRound } from "lucide-react";

import { LogoutButton } from "@/components/auth/logout-button";
import { NotificationBell } from "@/components/notifications/notification-bell";
import { Button } from "@/components/ui/button";
import { getCurrentUser } from "@/lib/session";

/** Header right side: depends on the session, so it is rendered per request inside <Suspense>. */
export async function UserNav() {
  let user = null;
  try {
    user = await getCurrentUser();
  } catch {
    user = null; // API down: show the logged-out header instead of crashing every page
  }

  if (!user) {
    return (
      <>
        <Button variant="ghost" size="sm" asChild>
          <Link href="/login">Log in</Link>
        </Button>
        <Button size="sm" asChild>
          <Link href="/register">Sign up</Link>
        </Button>
      </>
    );
  }
  return (
    <>
      <Button variant="ghost" size="sm" asChild className="hidden md:inline-flex">
        <Link href="/recommendations">
          <Sparkles aria-hidden /> For you
        </Link>
      </Button>
      <Button variant="ghost" size="sm" asChild className="hidden md:inline-flex">
        <Link href="/applications">
          <ClipboardList aria-hidden /> Applications
        </Link>
      </Button>
      <Button variant="ghost" size="sm" asChild className="hidden sm:inline-flex">
        <Link href="/saved">
          <Bookmark aria-hidden /> Saved
        </Link>
      </Button>
      <Button variant="ghost" size="sm" asChild className="hidden lg:inline-flex">
        <Link href="/profile">
          <UserRound aria-hidden /> Profile
        </Link>
      </Button>
      {user.role === "admin" && (
        <Button variant="ghost" size="sm" asChild>
          <Link href="/admin">
            <ShieldCheck aria-hidden /> Admin
          </Link>
        </Button>
      )}
      <Button variant="ghost" size="sm" asChild>
        <Link href="/dashboard">
          <LayoutDashboard aria-hidden /> Dashboard
        </Link>
      </Button>
      <NotificationBell />
      <LogoutButton />
    </>
  );
}
