/**
 * Typed client for the FastAPI backend. Every backend call goes through this file.
 *
 * Server Components call the API from the Next.js server, so they may use an internal URL
 * (API_INTERNAL_URL, e.g. http://backend:8000 inside Docker later). Browser code can only use
 * NEXT_PUBLIC_API_URL. Locally both are http://localhost:8000.
 *
 * Authentication uses an httpOnly cookie set by the API. The browser sends it automatically
 * (credentials: "include"); server-side calls forward it explicitly (see lib/session.ts).
 */
import type {
  AdminDocumentRow,
  AdminOpportunityDetail,
  AdminOpportunityRow,
  AdminOverview,
  AdminReference,
  ListingStatus,
  OpportunityInput,
  SourceType,
  ApplicationDetail,
  ApplicationStats,
  ApplicationStatus,
  ApplicationSummary,
  AuthResponse,
  Eligibility,
  FilterOptions,
  HealthResponse,
  OpportunityDetail,
  OpportunityPage,
  Profile,
  Recommendations,
  AssistantAnswer,
  KnowledgeDocument,
  SimilarOpportunity,
  ProfileInput,
  ProfileOptions,
  PublicStats,
  SavedOpportunity,
  User,
  NotificationFeed,
  NotificationPreferences,
  PlatformAnalytics,
} from "@/lib/types";

const PUBLIC_API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function baseUrl(): string {
  if (typeof window === "undefined") {
    return process.env.API_INTERNAL_URL ?? PUBLIC_API_URL;
  }
  return PUBLIC_API_URL;
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number | null,
    /** Extra fields FastAPI sent in an object-shaped "detail" (e.g. application_id on 409). */
    public readonly detail: Record<string, unknown> | null = null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** Turn FastAPI error bodies ({detail: "..."} or a 422 list) into one readable sentence. */
async function readError(response: Response): Promise<ApiError> {
  const fallback = `Request failed with status ${response.status}.`;
  try {
    const body = await response.json();
    const detail = body?.detail;
    if (typeof detail === "string") return new ApiError(detail, response.status);
    if (Array.isArray(detail) && detail[0]?.msg) {
      return new ApiError(String(detail[0].msg).replace(/^Value error, /, ""), response.status);
    }
    if (detail && typeof detail === "object") {
      const message = typeof detail.message === "string" ? detail.message : fallback;
      return new ApiError(message, response.status, detail as Record<string, unknown>);
    }
  } catch {
    // body was not JSON
  }
  return new ApiError(fallback, response.status);
}

type RequestOptions = {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  /** Server-side only: the incoming request's Cookie header, forwarded to the API. */
  cookieHeader?: string;
};

async function request<T>(path: string, { method = "GET", body, cookieHeader }: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (cookieHeader) headers["Cookie"] = cookieHeader;

  let response: Response;
  try {
    response = await fetch(`${baseUrl()}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: "include", // browser: send/receive the auth cookie
      cache: "no-store", // always show current database values
    });
  } catch {
    throw new ApiError("The OpportunityOS API is not reachable.", null);
  }
  if (!response.ok) {
    throw await readError(response);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const api = {
  health: () => request<HealthResponse>("/api/health"),
  publicStats: () => request<PublicStats>("/api/public/stats"),

  // ---- auth (called from the browser) ----
  register: (data: { full_name: string; email: string; password: string }) =>
    request<AuthResponse>("/api/auth/register", { method: "POST", body: data }),
  login: (data: { email: string; password: string }) =>
    request<AuthResponse>("/api/auth/login", { method: "POST", body: data }),
  logout: () => request<void>("/api/auth/logout", { method: "POST" }),

  // ---- called from the server with the forwarded cookie ----
  me: (cookieHeader: string) => request<User>("/api/auth/me", { cookieHeader }),
  adminOverview: (cookieHeader: string) => request<AdminOverview>("/api/admin/overview", { cookieHeader }),
  adminAnalytics: (cookieHeader: string) => request<PlatformAnalytics>("/api/admin/analytics", { cookieHeader }),
  runReminders: () => request<{ created: number }>("/api/admin/notifications/run", { method: "POST" }),

  // Notifications (opening them also creates any reminders that are now due)
  notifications: (cookieHeader: string) => request<NotificationFeed>("/api/notifications", { cookieHeader }),
  unreadCount: (cookieHeader: string) =>
    request<{ unread_count: number }>("/api/notifications/unread-count", { cookieHeader }),
  markNotificationRead: (id: number) => request<void>(`/api/notifications/${id}/read`, { method: "POST" }),
  markAllNotificationsRead: () => request<{ marked: number }>("/api/notifications/read-all", { method: "POST" }),
  notificationPreferences: (cookieHeader: string) =>
    request<NotificationPreferences>("/api/notifications/preferences", { cookieHeader }),
  saveNotificationPreferences: (body: NotificationPreferences) =>
    request<NotificationPreferences>("/api/notifications/preferences", { method: "PUT", body }),

  // ---- discovery (server; the cookie is forwarded only so "is_saved" can be filled in) ----
  searchOpportunities: (query: URLSearchParams, cookieHeader?: string) =>
    request<OpportunityPage>(`/api/opportunities?${query.toString()}`, { cookieHeader }),
  filterOptions: () => request<FilterOptions>("/api/opportunities/filters"),
  opportunity: (slug: string, cookieHeader?: string) =>
    request<OpportunityDetail>(`/api/opportunities/${encodeURIComponent(slug)}`, { cookieHeader }),
  savedOpportunities: (cookieHeader: string) => request<SavedOpportunity[]>("/api/me/saved", { cookieHeader }),

  // ---- saved items (browser) ----
  save: (opportunityId: number) => request<{ saved: boolean }>(`/api/me/saved/${opportunityId}`, { method: "PUT" }),
  unsave: (opportunityId: number) => request<void>(`/api/me/saved/${opportunityId}`, { method: "DELETE" }),

  // ---- profile + eligibility ----
  profile: (cookieHeader: string) => request<Profile>("/api/me/profile", { cookieHeader }),
  profileOptions: () => request<ProfileOptions>("/api/reference/profile-options"),
  updateProfile: (body: ProfileInput) => request<Profile>("/api/me/profile", { method: "PUT", body }),
  eligibility: (slug: string, cookieHeader: string) =>
    request<Eligibility>(`/api/opportunities/${encodeURIComponent(slug)}/eligibility`, { cookieHeader }),

  // ---- AI recommendations (server; cookie forwarded) ----
  recommendations: (cookieHeader: string, limit = 10) =>
    request<Recommendations>(`/api/me/recommendations?limit=${limit}`, { cookieHeader }),
  similar: (slug: string, limit = 4) =>
    request<SimilarOpportunity[]>(`/api/opportunities/${encodeURIComponent(slug)}/similar?limit=${limit}`),

  // ---- admin: reads from the server (cookie forwarded) ----
  adminOpportunities: (cookieHeader: string, query: URLSearchParams) =>
    request<AdminOpportunityRow[]>(`/api/admin/opportunities?${query.toString()}`, { cookieHeader }),
  adminOpportunity: (id: number, cookieHeader: string) =>
    request<AdminOpportunityDetail>(`/api/admin/opportunities/${id}`, { cookieHeader }),
  adminReference: (cookieHeader: string) => request<AdminReference>("/api/admin/reference", { cookieHeader }),
  adminDocuments: (cookieHeader: string) => request<AdminDocumentRow[]>("/api/admin/documents", { cookieHeader }),

  // ---- admin: writes from the browser ----
  adminOpportunityFromBrowser: (id: number) => request<AdminOpportunityDetail>(`/api/admin/opportunities/${id}`),
  adminDocumentsFromBrowser: () => request<AdminDocumentRow[]>("/api/admin/documents"),
  createOpportunity: (body: OpportunityInput) =>
    request<AdminOpportunityDetail>("/api/admin/opportunities", { method: "POST", body }),
  updateOpportunity: (id: number, body: OpportunityInput & { version: number }) =>
    request<AdminOpportunityDetail>(`/api/admin/opportunities/${id}`, { method: "PUT", body }),
  changeListingStatus: (id: number, body: { to_status: ListingStatus; version: number }) =>
    request<AdminOpportunityDetail>(`/api/admin/opportunities/${id}/status`, { method: "POST", body }),
  verifyListing: (
    id: number,
    body: { action: "verified" | "marked_needs_review" | "unverified"; note: string; source_id: number | null; version: number },
  ) => request<AdminOpportunityDetail>(`/api/admin/opportunities/${id}/verification`, { method: "POST", body }),
  addSource: (id: number, body: { url: string; source_type: SourceType; title: string | null; is_primary: boolean }) =>
    request<AdminOpportunityDetail>(`/api/admin/opportunities/${id}/sources`, { method: "POST", body }),
  deleteSource: (id: number, sourceId: number) =>
    request<AdminOpportunityDetail>(`/api/admin/opportunities/${id}/sources/${sourceId}`, { method: "DELETE" }),
  reviewDocument: (id: number, review_status: "approved" | "rejected") =>
    request<void>(`/api/admin/documents/${id}`, { method: "PATCH", body: { review_status } }),
  deleteDocument: (id: number) => request<void>(`/api/admin/documents/${id}`, { method: "DELETE" }),

  // ---- document assistant ----
  documents: (slug: string) => request<KnowledgeDocument[]>(`/api/opportunities/${encodeURIComponent(slug)}/documents`),
  ask: (slug: string, question: string) =>
    request<AssistantAnswer>(`/api/opportunities/${encodeURIComponent(slug)}/ask`, { method: "POST", body: { question } }),

  // ---- applications: reads from the server (cookie forwarded) ----
  applications: (cookieHeader: string, status?: ApplicationStatus) =>
    request<ApplicationSummary[]>(`/api/applications${status ? `?status=${status}` : ""}`, { cookieHeader }),
  application: (id: number, cookieHeader: string) => request<ApplicationDetail>(`/api/applications/${id}`, { cookieHeader }),
  applicationStats: (cookieHeader: string) => request<ApplicationStats>("/api/applications/stats", { cookieHeader }),

  // ---- applications: writes from the browser ----
  applicationFromBrowser: (id: number) => request<ApplicationDetail>(`/api/applications/${id}`),
  startApplication: (opportunityId: number) =>
    request<ApplicationDetail>("/api/applications", { method: "POST", body: { opportunity_id: opportunityId } }),
  changeStatus: (id: number, body: { to_status: ApplicationStatus; version: number; message?: string }) =>
    request<ApplicationDetail>(`/api/applications/${id}/status`, { method: "POST", body }),
  updateApplication: (
    id: number,
    body: { version: number; notes?: string | null; personal_deadline?: string | null; outcome_note?: string | null },
  ) => request<ApplicationDetail>(`/api/applications/${id}`, { method: "PATCH", body }),
  deleteApplication: (id: number) => request<void>(`/api/applications/${id}`, { method: "DELETE" }),
  addTask: (id: number, body: { title: string; task_type: "task" | "document"; due_date?: string | null }) =>
    request<ApplicationDetail>(`/api/applications/${id}/tasks`, { method: "POST", body }),
  updateTask: (id: number, taskId: number, body: { is_done?: boolean }) =>
    request<ApplicationDetail>(`/api/applications/${id}/tasks/${taskId}`, { method: "PATCH", body }),
  deleteTask: (id: number, taskId: number) =>
    request<ApplicationDetail>(`/api/applications/${id}/tasks/${taskId}`, { method: "DELETE" }),
};

/** Multipart upload (the JSON helper above cannot send files). Admin only. */
export async function uploadDocument(file: File, opportunityId: number | null): Promise<{ id: number; page_count: number; chunk_count: number }> {
  const form = new FormData();
  form.append("file", file);
  if (opportunityId !== null) form.append("opportunity_id", String(opportunityId));
  let response: Response;
  try {
    response = await fetch(`${PUBLIC_API_URL}/api/admin/documents`, { method: "POST", body: form, credentials: "include" });
  } catch {
    throw new ApiError("Cannot reach the API. Is the backend running?", null);
  }
  if (!response.ok) throw await readError(response);
  return response.json();
}

/** Browser link to an approved PDF, optionally opened at a page (PDF viewers understand #page=N). */
export function documentUrl(documentId: number, page?: number): string {
  return `${PUBLIC_API_URL}/api/documents/${documentId}/file${page ? `#page=${page}` : ""}`;
}

export { PUBLIC_API_URL };
