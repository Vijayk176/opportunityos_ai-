"use client";

import { useState, useTransition } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { BellOff, CalendarClock, CheckCheck, Info, Megaphone, Target } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { api, ApiError } from "@/lib/api";
import type { AppNotification, NotificationType } from "@/lib/types";

const TYPE_META: Record<NotificationType, { label: string; icon: typeof Info }> = {
  deadline_upcoming: { label: "Deadline", icon: CalendarClock },
  reminder: { label: "Your target", icon: Target },
  status_changed: { label: "Listing update", icon: Megaphone },
  system: { label: "Listing update", icon: Info },
};

const when = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" });

export function NotificationCenter({ items, unreadCount }: { items: AppNotification[]; unreadCount: number }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function run(action: () => Promise<unknown>) {
    setError(null);
    startTransition(async () => {
      await action()
        .then(() => router.refresh())
        .catch((e: unknown) => setError(e instanceof ApiError ? e.message : "Something went wrong."));
    });
  }

  if (items.length === 0) {
    return (
      <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed p-10 text-center">
        <BellOff className="size-8 text-muted-foreground" aria-hidden />
        <p className="font-medium">No notifications yet</p>
        <p className="max-w-md text-sm text-muted-foreground">
          Save or track an opportunity. When its deadline gets close, a reminder appears here once (never twice).
        </p>
        <Button asChild>
          <Link href="/opportunities">Discover opportunities</Link>
        </Button>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground" aria-live="polite">
          {unreadCount === 0 ? "All caught up." : `${unreadCount} unread`}
        </p>
        <Button variant="outline" size="sm" disabled={pending || unreadCount === 0}
                onClick={() => run(() => api.markAllNotificationsRead())}>
          <CheckCheck aria-hidden /> Mark all as read
        </Button>
      </div>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      <ul className="flex flex-col gap-2">
        {items.map((n) => {
          const meta = TYPE_META[n.type];
          const Icon = meta.icon;
          return (
            <li key={n.id}>
              <Card className={`flex-row items-start gap-3 p-4 ${n.is_read ? "opacity-75" : "border-accent/60"}`}>
                <Icon className="mt-0.5 size-5 shrink-0 text-accent" aria-hidden />
                <div className="flex min-w-0 flex-1 flex-col gap-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={n.is_read ? "outline" : "accent"}>{meta.label}</Badge>
                    {!n.is_read && <span className="text-xs font-semibold">New</span>}
                    <time className="text-xs text-muted-foreground" dateTime={n.created_at}>
                      {when.format(new Date(n.created_at))}
                    </time>
                  </div>
                  <p className="font-medium leading-snug">{n.title}</p>
                  {n.body && <p className="text-sm text-muted-foreground">{n.body}</p>}
                  <div className="mt-1 flex flex-wrap gap-2">
                    {n.link_path && (
                      <Button size="sm" variant="outline" asChild>
                        <Link href={n.link_path}
                              onClick={() => { if (!n.is_read) void api.markNotificationRead(n.id).catch(() => null); }}>
                          Open
                        </Link>
                      </Button>
                    )}
                    {!n.is_read && (
                      <Button size="sm" variant="ghost" disabled={pending}
                              onClick={() => run(() => api.markNotificationRead(n.id))}>
                        Mark as read
                      </Button>
                    )}
                  </div>
                </div>
              </Card>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
