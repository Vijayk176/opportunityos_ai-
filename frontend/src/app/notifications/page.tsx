import type { Metadata } from "next";
import { Suspense } from "react";
import { redirect } from "next/navigation";

import { NotificationCenter } from "@/components/notifications/notification-center";
import { ReminderSettings } from "@/components/notifications/reminder-settings";
import { api } from "@/lib/api";
import { cookieHeader, getCurrentUser } from "@/lib/session";

export const metadata: Metadata = { title: "Notifications" };

async function NotificationsContent() {
  const user = await getCurrentUser();
  if (!user) redirect("/login?next=/notifications");
  const cookie = await cookieHeader();
  const [feed, preferences] = await Promise.all([api.notifications(cookie), api.notificationPreferences(cookie)]);
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_20rem]">
      <NotificationCenter items={feed.items} unreadCount={feed.unread_count} />
      <aside>
        <ReminderSettings initial={preferences} />
      </aside>
    </div>
  );
}

export default function NotificationsPage() {
  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6 px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-semibold tracking-tight">Notifications</h1>
      <Suspense fallback={<div className="h-64 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
        <NotificationsContent />
      </Suspense>
    </div>
  );
}
