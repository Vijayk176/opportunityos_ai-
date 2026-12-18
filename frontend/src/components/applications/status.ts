import type { ApplicationStatus } from "@/lib/types";

export const STATUS_ORDER: ApplicationStatus[] = [
  "interested",
  "planning",
  "in_progress",
  "submitted",
  "interview",
  "accepted",
  "rejected",
  "withdrawn",
];

export const STATUS_LABELS: Record<ApplicationStatus, string> = {
  interested: "Interested",
  planning: "Planning",
  in_progress: "Preparing",
  submitted: "Submitted",
  interview: "Interview",
  accepted: "Accepted",
  rejected: "Not selected",
  withdrawn: "Withdrawn",
};

export const STATUS_VARIANT: Record<
  ApplicationStatus,
  "default" | "secondary" | "accent" | "warning" | "success" | "destructive" | "outline"
> = {
  interested: "outline",
  planning: "secondary",
  in_progress: "accent",
  submitted: "default",
  interview: "warning",
  accepted: "success",
  rejected: "destructive",
  withdrawn: "outline",
};
