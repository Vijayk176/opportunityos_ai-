/** TypeScript mirrors of the FastAPI response schemas (backend/app/schemas). */

export type HealthResponse = {
  status: "ok" | "error";
  database: "connected" | "unreachable";
  postgres_version?: string;
  pgvector_version?: string | null;
};

export type PublicStats = {
  open_opportunities: number;
  expired_opportunities: number;
  categories: number;
  countries: number;
  fully_funded_open: number;
  sample_data_only: boolean;
};

export type UserRole = "student" | "admin";

export type User = {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  created_at: string;
  last_login_at: string | null;
};

export type AuthResponse = {
  user: User;
  access_token: string;
  token_type: "bearer";
};

export type AdminOverview = {
  users_by_role: Record<string, number>;
  listings_by_status: Record<string, number>;
  listings_by_verification: Record<string, number>;
  published_needing_review: number;
  documents_by_review: Record<string, number>;
  applications_total: number;
  deadlines_next_14_days: number;
};

// ---- opportunity discovery ----

export type FundingType = "fully_funded" | "partially_funded" | "unfunded" | "unknown";
export type SortOption = "relevance" | "deadline" | "newest";

export type OpportunitySummary = {
  id: number;
  slug: string;
  title: string;
  summary: string | null;
  category: { name: string; slug: string };
  organization_name: string;
  country_code: string | null;
  country_name: string | null;
  location_text: string | null;
  is_remote: boolean;
  funding_type: FundingType;
  deadline_at: string | null;
  deadline_timezone: string | null;
  is_rolling: boolean;
  is_expired: boolean;
  days_left: number | null;
  verification_status: "unverified" | "verified" | "needs_review";
  is_sample_data: boolean;
  is_saved: boolean;
};

export type OpportunityPage = {
  items: OpportunitySummary[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
};

export type EligibilityRule = {
  rule_type: string;
  operator: string;
  value_numeric: string | null;
  value_scale: string | null;
  value_text: string | null;
  is_mandatory: boolean;
  description: string;
  countries: string[];
  source_url: string | null;
};

export type OfficialSource = {
  url: string;
  source_type: string;
  title: string | null;
  is_primary: boolean;
  last_checked_at: string | null;
};

export type OpportunityDetail = OpportunitySummary & {
  description: string;
  benefits_text: string | null;
  application_url: string;
  organization_website: string | null;
  last_verified_at: string | null;
  published_at: string | null;
  degree_levels: string[];
  fields: string[];
  eligibility_rules: EligibilityRule[];
  sources: OfficialSource[];
  /** Set when the logged-in student already tracks this listing. */
  application_id: number | null;
};

export type FilterOption = { value: string; label: string; count: number };

export type FilterOptions = {
  categories: FilterOption[];
  countries: FilterOption[];
  funding_types: FilterOption[];
  degree_levels: FilterOption[];
};

export type SavedOpportunity = OpportunitySummary & { saved_at: string };

// ---- application command center ----

export type ApplicationStatus =
  | "interested"
  | "planning"
  | "in_progress"
  | "submitted"
  | "interview"
  | "accepted"
  | "rejected"
  | "withdrawn";

export type OpportunityBrief = {
  id: number;
  slug: string;
  title: string;
  organization_name: string;
  category_name: string;
  deadline_at: string | null;
  is_rolling: boolean;
  is_expired: boolean;
  days_left: number | null;
  is_sample_data: boolean;
};

export type ApplicationSummary = {
  id: number;
  status: ApplicationStatus;
  personal_deadline: string | null;
  submitted_at: string | null;
  created_at: string;
  updated_at: string;
  version: number;
  tasks_total: number;
  tasks_done: number;
  opportunity: OpportunityBrief;
};

export type ApplicationEvent = {
  id: number;
  event_type: "created" | "status_changed" | "note_updated" | "task_added" | "task_completed" | "deadline_changed";
  from_status: ApplicationStatus | null;
  to_status: ApplicationStatus | null;
  message: string | null;
  created_at: string;
};

export type ApplicationTask = {
  id: number;
  title: string;
  task_type: "task" | "document";
  is_required: boolean;
  due_date: string | null;
  is_done: boolean;
  completed_at: string | null;
};

export type ApplicationDetail = ApplicationSummary & {
  notes: string | null;
  outcome_note: string | null;
  allowed_next_statuses: ApplicationStatus[];
  events: ApplicationEvent[];
  tasks: ApplicationTask[];
};

export type ApplicationStats = {
  total: number;
  active: number;
  by_status: { status: ApplicationStatus; count: number }[];
  open_tasks: number;
  upcoming: {
    application_id: number;
    opportunity_title: string;
    kind: "official" | "personal" | "task";
    label: string;
    due: string;
    days_left: number;
  }[];
};

// ---- profile + eligibility ----

export type CgpaScale = "4.00" | "5.00" | "10.00";
export type FundingPreference = "any" | "fully_funded" | "partially_funded";

export type ProfileInput = {
  degree_level_code: string | null;
  academic_field_slug: string | null;
  institution_name: string | null;
  cgpa: string | null;
  cgpa_scale: CgpaScale;
  graduation_year: number | null;
  nationality_code: string | null;
  residence_country_code: string | null;
  interests_text: string | null;
  preferred_countries: string[];
  preferred_categories: string[];
  funding_preference: FundingPreference;
};

export type Profile = ProfileInput & {
  full_name: string;
  email: string;
  completeness: number;
  missing_fields: string[];
};

export type Option = { value: string; label: string };

export type ProfileOptions = {
  degree_levels: Option[];
  fields: Option[];
  countries: Option[];
  categories: Option[];
};

export type EligibilityStatus = "satisfied" | "failed" | "unknown";

export type Eligibility = {
  opportunity_id: number;
  verdict: "eligible" | "possibly_eligible" | "not_eligible";
  summary: string;
  counts: Record<EligibilityStatus, number>;
  checks: {
    key: string;
    label: string;
    status: EligibilityStatus;
    is_mandatory: boolean;
    requirement: string;
    explanation: string;
    source_url: string | null;
  }[];
  missing_profile_fields: string[];
};

// ---- recommendations ----
export type ScoreParts = { semantic: number; keyword: number; category: number; country: number; funding: number };

export type Recommendation = Omit<OpportunitySummary, "is_saved"> & {
  score: number;
  score_parts: ScoreParts;
  eligibility: "eligible" | "possibly_eligible";
  reasons: string[];
};

export type Recommendations = {
  items: Recommendation[];
  hidden_not_eligible: number;
  uses_semantic_model: boolean;
  has_preferences: boolean;
  model: string;
  weights: ScoreParts;
};

export type SimilarOpportunity = {
  id: number;
  slug: string;
  title: string;
  category_name: string;
  organization_name: string;
  funding_type: FundingType;
  deadline_at: string | null;
  is_rolling: boolean;
  days_left: number | null;
  is_sample_data: boolean;
  similarity: number;
};

// ---- document assistant (RAG) ----
export type KnowledgeDocument = {
  id: number;
  original_filename: string;
  page_count: number | null;
  created_at: string;
};

export type AnswerSource = {
  n: number;
  document_id: number;
  document_name: string;
  page_number: number;
  excerpt: string;
  similarity: number | null;
  semantic_rank: number | null;
  keyword_rank: number | null;
};

export type AssistantAnswer = {
  found: boolean;
  answer: string;
  mode: "extractive" | "llm";
  sources: AnswerSource[];
  retrieval_model: string;
  llm_model: string | null;
  notes: string[];
};

// ---- admin: listings, verification, documents ----
export type ListingStatus = "draft" | "under_review" | "published" | "archived";
export type VerificationStatus = "unverified" | "verified" | "needs_review";
export type RuleType = "min_cgpa" | "nationality" | "residency" | "max_age" | "language" | "work_experience" | "other";
export type RuleOperator = "gte" | "lte" | "in" | "not_in" | "text";
export type SourceType = "official_webpage" | "official_pdf" | "announcement" | "other";

export type AdminRule = {
  rule_type: RuleType;
  operator: RuleOperator;
  value_numeric: string | null;
  value_scale: string | null;
  value_text: string | null;
  is_mandatory: boolean;
  description: string;
  countries: string[];
};

export type AdminOpportunityRow = {
  id: number;
  slug: string;
  title: string;
  status: ListingStatus;
  verification_status: VerificationStatus;
  version: number;
  organization_name: string;
  category_name: string;
  deadline_at: string | null;
  is_rolling: boolean;
  is_sample_data: boolean;
  document_count: number;
  application_count: number;
  updated_at: string;
};

export type OpportunityInput = {
  title: string;
  summary: string | null;
  description: string;
  category_slug: string;
  organization_id: number;
  country_code: string | null;
  location_text: string | null;
  is_remote: boolean;
  funding_type: FundingType;
  benefits_text: string | null;
  deadline_at: string | null;
  deadline_timezone: string | null;
  is_rolling: boolean;
  application_url: string;
  degree_levels: string[];
  field_slugs: string[];
  rules: AdminRule[];
};

export type AdminSource = {
  id: number;
  url: string;
  source_type: SourceType;
  title: string | null;
  is_primary: boolean;
  last_checked_at: string | null;
};

export type VerificationEvent = {
  id: number;
  action: string;
  note: string | null;
  field_name: string | null;
  old_value: string | null;
  new_value: string | null;
  admin_name: string;
  source_url: string | null;
  created_at: string;
};

export type AdminOpportunityDetail = OpportunityInput & {
  id: number;
  slug: string;
  status: ListingStatus;
  verification_status: VerificationStatus;
  last_verified_at: string | null;
  published_at: string | null;
  is_sample_data: boolean;
  version: number;
  updated_at: string;
  embedding_model: string | null;
  rules: (AdminRule & { id: number })[];
  sources: AdminSource[];
  verification_events: VerificationEvent[];
  allowed_status_changes: ListingStatus[];
};

export type AdminReference = {
  organizations: Option[];
  categories: Option[];
  degree_levels: Option[];
  fields: Option[];
  countries: Option[];
};

export type AdminDocumentRow = {
  id: number;
  original_filename: string;
  opportunity_id: number | null;
  opportunity_title: string | null;
  page_count: number | null;
  chunk_count: number;
  file_size_bytes: number;
  processing_status: string;
  review_status: "pending" | "approved" | "rejected";
  uploaded_by_name: string;
  created_at: string;
};

export type ConflictDetail = {
  message: string;
  current_version: number | null;
  updated_at: string | null;
  updated_by: string | null;
};

export type NotificationType = "deadline_upcoming" | "reminder" | "status_changed" | "system";

export type AppNotification = {
  id: number;
  type: NotificationType;
  title: string;
  body: string | null;
  link_path: string | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
};

export type NotificationFeed = { items: AppNotification[]; unread_count: number };

export type NotificationPreferences = { reminder_days_before: number; in_app_notifications: boolean };

export type PlatformAnalytics = {
  weeks: number;
  weekly: {
    week_start: string;
    new_students: number;
    applications_started: number;
    applications_submitted: number;
    total_students: number;
  }[];
  application_funnel: { status: ApplicationStatus; count: number }[];
  listings_by_category: { category: string; open: number; expired: number; in_preparation: number }[];
  deadlines_by_week: { week_start: string; closing: number }[];
  most_interest: { id: number; title: string; slug: string; saves: number; applications: number; rank: number }[];
  notifications: { total: number; read: number; deadline_reminders: number; last_7_days: number };
  sample_data_only: boolean;
};
