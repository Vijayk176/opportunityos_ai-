"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { BellRing } from "lucide-react";

import { Button } from "@/components/ui/button";
import { api, ApiError } from "@/lib/api";

/** Creates every reminder that is due for all students. Pressing it twice is harmless (UNIQUE dedupe key). */
export function RunRemindersButton() {
  const router = useRouter();
  const [message, setMessage] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Button variant="outline" size="sm" disabled={pending} onClick={() => {
        setMessage(null);
        startTransition(async () => {
          await api.runReminders()
            .then(({ created }) => {
              setMessage(created === 0 ? "No new reminders were due (existing ones are never repeated)."
                                       : `Created ${created} new reminder${created === 1 ? "" : "s"}.`);
              router.refresh();
            })
            .catch((e: unknown) => setMessage(e instanceof ApiError ? e.message : "Could not run reminders."));
        });
      }}>
        <BellRing aria-hidden /> Send due reminders now
      </Button>
      {message && <p role="status" className="text-sm text-muted-foreground">{message}</p>}
    </div>
  );
}
