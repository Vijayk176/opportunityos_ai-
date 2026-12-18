import { BellRing, Bot, ClipboardList, Database, ListChecks, Search, ShieldCheck, Sparkles } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

type Feature = {
  title: string;
  description: string;
  icon: typeof Search;
  status: "available" | "in-development";
};

// Status is honest: only what is implemented and tested is marked "available".
const FEATURES: Feature[] = [
  {
    title: "Secure accounts",
    description: "Argon2-hashed passwords, httpOnly session cookies and student/admin roles enforced by the API.",
    icon: ShieldCheck,
    status: "available",
  },
  {
    title: "Relational + vector database",
    description: "27 normalized PostgreSQL tables with constraints, triggers, full-text search and pgvector.",
    icon: Database,
    status: "available",
  },
  {
    title: "Smart discovery",
    description: "Search, filter and sort opportunities by category, country, funding and deadline.",
    icon: Search,
    status: "available",
  },
  {
    title: "Explainable eligibility",
    description: "Every requirement is shown as satisfied, not satisfied or unknown, with its official source.",
    icon: ListChecks,
    status: "available",
  },
  {
    title: "Explainable AI recommendations",
    description: "A free local AI model plus your preferences rank listings. Ineligible ones are hidden; every pick shows why.",
    icon: Sparkles,
    status: "available",
  },
  {
    title: "Application command center",
    description: "Track status, tasks and documents. Every change is recorded in an auditable history.",
    icon: ClipboardList,
    status: "available",
  },
  {
    title: "Document-grounded assistant",
    description: "Ask questions about official PDFs. Answers quote the document and link to the exact page, or say \"not found\".",
    icon: Bot,
    status: "available",
  },
  {
    title: "Deadline reminders",
    description: "In-app reminders before personal and official deadlines, without duplicates.",
    icon: BellRing,
    status: "in-development",
  },
];

export function Features() {
  return (
    <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
      <div className="mb-8 max-w-2xl">
        <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">Built around how students really apply</h2>
        <p className="mt-2 text-muted-foreground">Each module is built and tested in phases.</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {FEATURES.map(({ title, description, icon: Icon, status }) => (
          <Card key={title}>
            <div className="flex items-center justify-between">
              <span className="flex size-10 items-center justify-center rounded-lg bg-secondary">
                <Icon className="size-5 text-primary dark:text-accent" aria-hidden />
              </span>
              {status === "available" ? (
                <Badge variant="success">Available</Badge>
              ) : (
                <Badge variant="secondary">In development</Badge>
              )}
            </div>
            <CardHeader>
              <CardTitle>{title}</CardTitle>
              <CardDescription>{description}</CardDescription>
            </CardHeader>
          </Card>
        ))}
      </div>
    </section>
  );
}
