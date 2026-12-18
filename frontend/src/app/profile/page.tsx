import type { Metadata } from "next";
import { Suspense } from "react";
import { redirect } from "next/navigation";

import { ProfileForm } from "@/components/profile/profile-form";
import { api } from "@/lib/api";
import { cookieHeader, getCurrentUser } from "@/lib/session";

export const metadata: Metadata = { title: "My profile" };

async function ProfileContent() {
  const user = await getCurrentUser();
  if (!user) redirect("/login?next=/profile");
  const [profile, options] = await Promise.all([api.profile(await cookieHeader()), api.profileOptions()]);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-3 rounded-xl border bg-card p-5">
        <div className="flex items-center justify-between text-sm">
          <span className="font-medium">Profile {profile.completeness}% complete</span>
          {profile.missing_fields.length > 0 && (
            <span className="text-muted-foreground">Missing: {profile.missing_fields.join(", ")}</span>
          )}
        </div>
        <div
          className="h-2 overflow-hidden rounded-full bg-secondary"
          role="progressbar"
          aria-label="Profile completeness"
          aria-valuenow={profile.completeness}
          aria-valuemin={0}
          aria-valuemax={100}
        >
          <div className="h-full rounded-full bg-accent" style={{ width: `${profile.completeness}%` }} />
        </div>
        <p className="text-xs text-muted-foreground">
          Missing information is shown as &quot;unknown&quot; in eligibility checks. It is never guessed.
        </p>
      </div>
      <ProfileForm profile={profile} options={options} />
    </div>
  );
}

export default function ProfilePage() {
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-10 sm:px-6">
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-semibold tracking-tight">My profile</h1>
        <p className="text-muted-foreground">Your answers are used to check eligibility rule by rule. Only you can see them.</p>
      </div>
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" aria-busy="true" />}>
        <ProfileContent />
      </Suspense>
    </div>
  );
}
