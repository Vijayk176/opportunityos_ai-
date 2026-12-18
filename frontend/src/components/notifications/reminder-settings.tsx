"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, ApiError } from "@/lib/api";
import type { NotificationPreferences } from "@/lib/types";

// Same limits as the database CHECK constraint: reminder_days_before BETWEEN 0 AND 90
const schema = z.object({
  reminder_days_before: z.number({ message: "Enter a number of days." }).int().min(0).max(90, "At most 90 days."),
  in_app_notifications: z.boolean(),
});

export function ReminderSettings({ initial }: { initial: NotificationPreferences }) {
  const router = useRouter();
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const [pending, startTransition] = useTransition();
  const { register, handleSubmit, formState: { errors } } = useForm<NotificationPreferences>({
    resolver: zodResolver(schema),
    defaultValues: initial,
  });

  const onSubmit = handleSubmit((values) => {
    setMessage(null);
    startTransition(async () => {
      await api.saveNotificationPreferences(values)
        .then(() => {
          setMessage({ ok: true, text: "Saved." });
          router.refresh();
        })
        .catch((e: unknown) => setMessage({ ok: false, text: e instanceof ApiError ? e.message : "Could not save." }));
    });
  });

  return (
    <Card className="gap-4">
      <CardHeader>
        <CardTitle className="text-base">Reminder settings</CardTitle>
        <CardDescription>
          Reminders cover listings you saved or are tracking. You also always get one in the final 24 hours.
        </CardDescription>
      </CardHeader>
      <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="reminder_days_before">Remind me this many days before a deadline</Label>
          <Input id="reminder_days_before" type="number" min={0} max={90} className="w-28"
                 aria-invalid={!!errors.reminder_days_before}
                 {...register("reminder_days_before", { valueAsNumber: true })} />
          {errors.reminder_days_before && (
            <p className="text-sm text-destructive">{errors.reminder_days_before.message}</p>
          )}
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" className="size-4 accent-[var(--accent)]" {...register("in_app_notifications")} />
          Show reminders in the app
        </label>
        <div className="flex items-center gap-3">
          <Button type="submit" disabled={pending}>Save settings</Button>
          {message && (
            <p role="status" className={`text-sm ${message.ok ? "text-muted-foreground" : "text-destructive"}`}>
              {message.text}
            </p>
          )}
        </div>
      </form>
    </Card>
  );
}
