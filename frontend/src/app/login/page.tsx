import type { Metadata } from "next";
import { Suspense } from "react";
import { redirect } from "next/navigation";

import { AuthCard } from "@/components/auth/auth-card";
import { LoginForm } from "@/components/auth/login-form";
import { getCurrentUser } from "@/lib/session";
import { safeNext } from "@/lib/safe-next";

export const metadata: Metadata = { title: "Log in" };

/** `next` is checked by safeNext: only paths on this site are allowed (prevents open-redirect attacks). */
async function LoginContent({ searchParams }: PageProps<"/login">) {
  if (await getCurrentUser()) redirect("/dashboard");
  const { next } = await searchParams;
  return <LoginForm next={safeNext(next)} />;
}

export default function LoginPage(props: PageProps<"/login">) {
  return (
    <AuthCard title="Welcome back" description="Log in to track applications and see your matches.">
      <Suspense fallback={<div className="h-64 animate-pulse rounded-md bg-muted" />}>
        <LoginContent {...props} />
      </Suspense>
    </AuthCard>
  );
}
