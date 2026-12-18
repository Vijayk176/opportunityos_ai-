import type { Metadata } from "next";
import { Suspense } from "react";
import { redirect } from "next/navigation";

import { AuthCard } from "@/components/auth/auth-card";
import { RegisterForm } from "@/components/auth/register-form";
import { getCurrentUser } from "@/lib/session";

export const metadata: Metadata = { title: "Create account" };

async function RegisterContent() {
  if (await getCurrentUser()) redirect("/dashboard");
  return <RegisterForm />;
}

export default function RegisterPage() {
  return (
    <AuthCard title="Create your student account" description="Free. Your data stays in your local database.">
      <Suspense fallback={<div className="h-80 animate-pulse rounded-md bg-muted" />}>
        <RegisterContent />
      </Suspense>
    </AuthCard>
  );
}
