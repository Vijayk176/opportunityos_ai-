import type { FundingType, OpportunitySummary } from "@/lib/types";

export const FUNDING_LABELS: Record<FundingType, string> = {
  fully_funded: "Fully funded",
  partially_funded: "Partially funded",
  unfunded: "Unfunded",
  unknown: "Funding not stated",
};

const dateFormat = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeZone: "UTC" });

export function formatDate(iso: string): string {
  return dateFormat.format(new Date(iso));
}

export function locationLabel(o: Pick<OpportunitySummary, "is_remote" | "location_text" | "country_name">): string {
  if (o.is_remote) return o.location_text ?? "Remote";
  return o.location_text ?? o.country_name ?? "Location not stated";
}

export type DeadlineState = {
  label: string;
  tone: "expired" | "urgent" | "soon" | "open" | "rolling" | "none";
};

/** Deadline wording used everywhere. days_left / is_expired come from the database view. */
export function deadlineState(
  o: Pick<OpportunitySummary, "deadline_at" | "is_rolling" | "is_expired" | "days_left">,
): DeadlineState {
  if (o.is_rolling) return { label: "Rolling deadline", tone: "rolling" };
  if (!o.deadline_at || o.days_left === null) return { label: "No deadline stated", tone: "none" };
  if (o.is_expired) return { label: `Closed on ${formatDate(o.deadline_at)}`, tone: "expired" };
  if (o.days_left <= 0) return { label: "Closes today", tone: "urgent" };
  if (o.days_left <= 7) return { label: `${o.days_left} day${o.days_left === 1 ? "" : "s"} left`, tone: "urgent" };
  if (o.days_left <= 30) return { label: `${o.days_left} days left`, tone: "soon" };
  return { label: `${o.days_left} days left`, tone: "open" };
}
