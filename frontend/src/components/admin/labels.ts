import type { ListingStatus, RuleType, SourceType, VerificationStatus } from "@/lib/types";

export const STATUS_LABELS: Record<ListingStatus, string> = {
  draft: "Draft",
  under_review: "Under review",
  published: "Published",
  archived: "Archived",
};

export const STATUS_ACTION_LABELS: Record<ListingStatus, string> = {
  draft: "Move back to draft",
  under_review: "Send to review",
  published: "Publish",
  archived: "Archive",
};

export const VERIFICATION_LABELS: Record<VerificationStatus, string> = {
  unverified: "Not verified",
  verified: "Verified",
  needs_review: "Needs review",
};

export const RULE_TYPE_LABELS: Record<RuleType, string> = {
  min_cgpa: "Minimum CGPA",
  nationality: "Nationality",
  residency: "Residency",
  max_age: "Maximum age",
  language: "Language",
  work_experience: "Work experience / year of study",
  other: "Other",
};

export const SOURCE_TYPE_LABELS: Record<SourceType, string> = {
  official_webpage: "Official web page",
  official_pdf: "Official PDF",
  announcement: "Announcement",
  other: "Other",
};

export const EVENT_LABELS: Record<string, string> = {
  verified: "Verified",
  marked_needs_review: "Marked as needs review",
  unverified: "Marked as not verified",
  field_confirmed: "Field confirmed",
  field_rejected: "Field rejected",
  source_checked: "Source checked",
};
