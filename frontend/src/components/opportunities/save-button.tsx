"use client";

import { useState, useTransition } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Bookmark, BookmarkCheck } from "lucide-react";

import { Button } from "@/components/ui/button";
import { api, ApiError } from "@/lib/api";

type Props = {
  opportunityId: number;
  initialSaved: boolean;
  isLoggedIn: boolean;
  /** Where to come back to after logging in. */
  returnTo: string;
  size?: "sm" | "default";
};

export function SaveButton({ opportunityId, initialSaved, isLoggedIn, returnTo, size = "sm" }: Props) {
  const router = useRouter();
  const [saved, setSaved] = useState(initialSaved);
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  if (!isLoggedIn) {
    return (
      <Button variant="outline" size={size} asChild>
        <Link href={`/login?next=${encodeURIComponent(returnTo)}`}>
          <Bookmark aria-hidden /> Log in to save
        </Link>
      </Button>
    );
  }

  function toggle() {
    setError(null);
    startTransition(async () => {
      try {
        if (saved) {
          await api.unsave(opportunityId);
        } else {
          await api.save(opportunityId);
        }
        setSaved(!saved);
        router.refresh(); // re-render server data (e.g. the Saved list) from the database
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          router.push(`/login?next=${encodeURIComponent(returnTo)}`);
          return;
        }
        setError(err instanceof ApiError ? err.message : "Could not update saved items.");
      }
    });
  }

  return (
    <div className="flex flex-col items-start gap-1">
      <Button variant={saved ? "accent" : "outline"} size={size} onClick={toggle} disabled={pending} aria-pressed={saved}>
        {saved ? <BookmarkCheck aria-hidden /> : <Bookmark aria-hidden />}
        {saved ? "Saved" : "Save"}
      </Button>
      {error && (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
