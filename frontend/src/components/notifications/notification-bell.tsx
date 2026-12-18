import Link from "next/link";
import { Bell } from "lucide-react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { cookieHeader } from "@/lib/session";

/** Header bell. The number is the real unread count from the database (and asking for it creates due reminders). */
export async function NotificationBell() {
  const data = await api.unreadCount(await cookieHeader()).catch(() => null);
  const unread = data?.unread_count ?? 0;
  const label = data === null ? "Notifications" : `Notifications, ${unread} unread`;
  return (
    <Button variant="ghost" size="sm" asChild>
      <Link href="/notifications" aria-label={label} title={label} className="relative">
        <Bell aria-hidden />
        {unread > 0 && (
          <span
            aria-hidden
            className="absolute -top-0.5 right-0.5 min-w-4 rounded-full bg-destructive px-1 text-center text-[10px] leading-4 font-semibold text-white tabular-nums"
          >
            {unread > 99 ? "99+" : unread}
          </span>
        )}
      </Link>
    </Button>
  );
}
