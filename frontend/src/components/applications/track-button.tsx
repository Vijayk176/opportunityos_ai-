"use client";

import { useState, useTransition } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ClipboardList, ClipboardPlus } from "lucide-react";

import { Button } from "@/components/ui/button";
import { api, ApiError } from "@/lib/api";

type Props = {
  opportunityId: number;
  applicationId: number | null;
  isLoggedIn: boolean;
  isExpired: boolean;
  returnTo: string;
};

/** Start tracking an application, or jump to the one that already exists. */
export function TrackButton({ opportunityId, applicationId, isLoggedIn, isExpired, returnTo }: Props) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  if (applicationId !== null) {
    return (
      <Button variant="outline" asChild>
        <Link href={`/applications/${applicationId}`}>
          <ClipboardList aria-hidden /> View your application
        </Link>
      </Button>
    );
  }
  if (isExpired) return null;
  if (!isLoggedIn) {
    return (
      <Button variant="outline" asChild>
        <Link href={`/login?next=${encodeURIComponent(returnTo)}`}>
          <ClipboardPlus aria-hidden /> Log in to track
        </Link>
      </Button>
    );
  }

  function start() {
    setError(null);
    startTransition(async () => {
      try {
        const created = await api.startApplication(opportunityId);
        router.push(`/applications/${created.id}`);
      } catch (err) {
        if (err instanceof ApiError && err.status === 409 && typeof err.detail?.application_id === "number") {
          router.push(`/applications/${err.detail.application_id}`);
          return;
        }
        setError(err instanceof ApiError ? err.message : "Could not start tracking.");
      }
    });
  }

  return (
    <div className="flex flex-col items-start gap-1">
      <Button variant="outline" onClick={start} disabled={pending}>
        <ClipboardPlus aria-hidden /> {pending ? "Starting…" : "Track application"}
      </Button>
      {error && (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
