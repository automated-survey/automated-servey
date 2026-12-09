export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// ---- types (mirror backend/app/schemas) ---------------------------------

export type ComponentState = "ok" | "error";

export interface HealthResponse {
  status: "ok" | "degraded";
  app: string;
  version: string;
  environment: string;
  components: Record<string, { status: ComponentState; detail: string | null }>;
}

export const SURVEY_STATUSES = [
  "discovered",
  "available",
  "in_progress",
  "awaiting_user_review",
  "completed",
  "rejected",
  "expired",
  "unavailable",
] as const;
export type SurveyStatus = (typeof SURVEY_STATUSES)[number];

export type IntegrationMode = "official_api" | "authorized_web" | "user_assisted" | "manual";

export interface Platform {
  id: number;
  slug: string;
  name: string;
  website_url: string | null;
  integration_mode: IntegrationMode;
  is_enabled: boolean;
  notes: string | null;
  connection_state: ConnectionState | null;
  connection_detail: string | null;
  connection_checked_at: string | null;
}

export type ConnectionState = "manual" | "connected" | "not_connected" | "error";
export type Capability =
  "manual_entry" | "browser_assist" | "validate_connection" | "discover_surveys" | "survey_details";

export interface PlatformIntegration {
  platform_id: number;
  adapter: string;
  mode: IntegrationMode;
  configured_mode: IntegrationMode;
  verified_integration: boolean;
  capabilities: Capability[];
  connection_state: ConnectionState | null;
  connection_detail: string | null;
  connection_checked_at: string | null;
  report: {
    summary: string;
    official_api: string;
    automation_terms: string;
    checked_on: string;
    sources: string[];
  };
}

export interface DiscoverResult {
  found: number;
  created: number[];
  duplicates: number;
  unavailable: number;
}

export interface Survey {
  id: number;
  platform_id: number;
  platform: Platform;
  external_id: string | null;
  title: string;
  description: string | null;
  /** Decimal as string, e.g. "1.50". Null means unknown, not zero. */
  estimated_reward: string | null;
  reward_currency: string | null;
  estimated_duration_minutes: number | null;
  /** Reward per estimated minute in the survey's own currency. Null when either is unknown. */
  reward_per_minute?: string | null;
  time_spent_minutes: number | null;
  survey_url: string | null;
  status: SurveyStatus;
  allowed_next_statuses: SurveyStatus[];
  discovered_at: string;
  expires_at: string | null;
  last_checked_at: string | null;
  source: "manual" | "adapter" | "import";
  metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface SurveyEvent {
  id: number;
  from_status: SurveyStatus | null;
  to_status: SurveyStatus;
  note: string | null;
  actor: string;
  created_at: string;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface CurrencyAmount {
  currency: string;
  amount: string;
}

export interface SurveySummary {
  total: number;
  by_status: Record<SurveyStatus, number>;
  platforms: number;
  open_estimated_rewards: CurrencyAmount[];
  completed_estimated_rewards: CurrencyAmount[];
}

export type SurveySort =
  | "discovered_at"
  | "estimated_reward"
  | "estimated_duration_minutes"
  | "reward_per_minute"
  | "expires_at"
  | "title"
  | "updated_at";

export interface SurveyQuery {
  q?: string;
  platform_id?: number[];
  status?: SurveyStatus[];
  min_reward?: string;
  max_duration?: number;
  sort?: SurveySort;
  order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}

export interface SurveyInput {
  platform_id: number;
  title: string;
  external_id?: string | null;
  description?: string | null;
  estimated_reward?: string | null;
  reward_currency?: string | null;
  estimated_duration_minutes?: number | null;
  time_spent_minutes?: number | null;
  survey_url?: string | null;
  expires_at?: string | null;
  status?: SurveyStatus;
}

export const QUESTION_CATEGORIES = [
  "demographics",
  "shopping_behavior",
  "product_preferences",
  "brand_awareness",
  "lifestyle",
  "personal_opinions",
  "employment",
  "household",
  "sensitive",
  "eligibility",
] as const;
export type QuestionCategory = (typeof QUESTION_CATEGORIES)[number];

export interface ProfileSettings {
  ai_profile_sharing: boolean;
  preferred_language: string;
  updated_at: string;
}

export interface ProfileFact {
  id: number;
  category: QuestionCategory;
  label: string;
  value: string;
  share_with_ai: boolean;
  is_sensitive: boolean;
  is_active: boolean;
  /** Other wordings of the question this answer is for. Autofill recognises them. */
  question_aliases: string[];
  source: string;
  last_confirmed_at: string;
  created_at: string;
  updated_at: string;
}

export type FactInput = Pick<
  ProfileFact,
  "category" | "label" | "value" | "share_with_ai" | "is_sensitive"
> & { question_aliases?: string[] };

export interface AssistantStatus {
  configured: boolean;
  model: string | null;
  profile_sharing_enabled: boolean;
}

export interface TranslationResult {
  translation: string;
  notes: string[];
}

export interface ExplanationResult {
  translation: string;
  what_is_being_asked: string;
  ambiguities: string[];
  vocabulary: { term: string; meaning_vi: string }[];
  requires_personal_experience: boolean;
}

export interface ClassificationResult {
  primary: QuestionCategory;
  categories: QuestionCategory[];
  requires_personal_experience: boolean;
  is_sensitive: boolean;
  is_eligibility: boolean;
  reason: string;
}

export interface DraftResponse {
  status: "draft" | "needs_input" | "blocked";
  suggested_answer: string | null;
  selected_options: string[];
  based_on_facts: { id: number; label: string }[];
  facts_shared: { id: number; label: string }[];
  missing_information: string[];
  message: string;
  ai_called: boolean;
}

export interface QuestionInput {
  question: string;
  options?: string[];
}

export type EarningStatus = "pending" | "confirmed" | "reversed";
export type TransactionType = "redemption" | "withdrawal" | "adjustment";
export type TransactionStatus = "pending" | "completed" | "failed";

export interface Earning {
  id: number;
  platform_id: number;
  platform: Platform;
  survey_id: number | null;
  amount: string;
  currency: string;
  status: EarningStatus;
  earned_at: string;
  confirmed_at: string | null;
  note: string | null;
  created_at: string;
  updated_at: string;
}

export interface EarningInput {
  platform_id?: number;
  survey_id?: number;
  amount: string;
  currency: string;
  status?: EarningStatus;
  note?: string | null;
}

export interface Transaction {
  id: number;
  platform_id: number;
  platform: Platform;
  type: TransactionType;
  amount: string;
  currency: string;
  status: TransactionStatus;
  method: string | null;
  occurred_at: string;
  note: string | null;
  created_at: string;
}

export interface TransactionInput {
  platform_id: number;
  type: TransactionType;
  amount: string;
  currency: string;
  status?: TransactionStatus;
  method?: string | null;
  note?: string | null;
}

export interface CurrencyTotals {
  currency: string;
  pending: string;
  confirmed: string;
  reversed: string;
  paid_out: string;
  adjustments: string;
  balance: string;
  hours_on_confirmed: string | null;
  per_hour: string | null;
}

export interface MonthPoint {
  month: string;
  currency: string;
  confirmed: string;
  pending: string;
}

export interface EarningsSummary {
  totals: CurrencyTotals[];
  monthly: MonthPoint[];
}

export type NotificationKind =
  | "new_survey"
  | "connection_issue"
  | "workflow_failure"
  | "approval_required"
  | "survey_unavailable"
  | "reward_updated"
  | "record_reward"
  | "survey_expiring";

export interface AppNotification {
  id: number;
  kind: NotificationKind;
  title: string;
  body: string | null;
  link: string | null;
  created_at: string;
  read_at: string | null;
}

export interface RecentSurveyEvent extends SurveyEvent {
  survey_id: number;
  survey_title: string;
  platform_name: string;
}

// ---- client -------------------------------------------------------------

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface ValidationItem {
  loc?: (string | number)[];
  msg?: string;
}

function errorMessage(body: unknown, status: number): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return (detail as ValidationItem[])
        .map((d) => {
          const field = d.loc?.filter((p) => p !== "body").join(".");
          return field ? `${field}: ${d.msg ?? "invalid"}` : (d.msg ?? "invalid");
        })
        .join("; ");
    }
  }
  return `Request failed (HTTP ${status})`;
}

export type RunStatus =
  "queued" | "running" | "waiting_for_user" | "completed" | "blocked" | "failed" | "cancelled";

export interface BrowserRun {
  id: number;
  start_url: string;
  survey_id: number | null;
  status: RunStatus;
  step: string | null;
  page_kind: string | null;
  current_url: string | null;
  captured: RunCaptured | null;
  error: string | null;
  cancel_requested: boolean;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface PageQuestion {
  selector: string;
  label: string;
  type: string;
  options: string[];
  required?: boolean;
  /** Declarations and eligibility checks: never filled or saved, you answer them. */
  answer_yourself?: boolean;
}

export interface QuestionTranslation {
  index: number;
  question_vi: string;
  options_vi: string[];
  explanation_vi: string;
}

export interface PageTranslation {
  items: QuestionTranslation[];
}

export type RunCaptured = {
  title?: string;
  questions?: PageQuestion[];
  translations?: PageTranslation;
} & Record<string, unknown>;

export interface AutofillItem {
  selector: string;
  field_label: string;
  field_type: string;
  fact_id: number;
  fact_label: string;
  value: string;
  /** exact: same wording as a saved question. similar: close wording, check it. */
  match?: "exact" | "similar";
}

export interface BrowserApproval {
  id: number;
  run_id: number;
  kind: "autofill" | "user_action";
  summary: string;
  payload: { items?: AutofillItem[]; page_kind?: string; handover?: boolean } | null;
  status: "pending" | "approved" | "rejected" | "expired";
  expires_at: string;
  decided_at: string | null;
  created_at: string;
}

export interface BrowserRunLog {
  id: number;
  level: "info" | "warning" | "error";
  message: string;
  data: Record<string, unknown> | null;
  created_at: string;
}

export interface BrowserRunDetail extends BrowserRun {
  logs: BrowserRunLog[];
  approvals: BrowserApproval[];
}

export interface BrowserStatus {
  enabled: boolean;
  headless: boolean;
  allowed_hosts: string[];
  max_sessions: number;
  active_runs: number;
}

export type WorkflowType =
  "survey_discovery" | "connection_health_check" | "survey_availability_check" | "data_sync";
export type JobRunStatus =
  "running" | "succeeded" | "skipped" | "failed" | "timed_out" | "cancelled";

export interface AutomationJob {
  id: number;
  workflow_type: WorkflowType;
  platform_id: number;
  platform_name: string;
  state: "active" | "paused";
  interval_minutes: number;
  timeout_seconds: number;
  max_retries: number;
  next_run_at: string | null;
  last_run_at: string | null;
  last_status: JobRunStatus | null;
  running_run_id: number | null;
  supported: boolean;
  support_note: string;
}

export interface AutomationRun {
  id: number;
  job_id: number;
  workflow_type: WorkflowType;
  platform_name: string;
  trigger: "scheduled" | "manual";
  status: JobRunStatus;
  attempts: number;
  summary: string | null;
  error: string | null;
  cancel_requested: boolean;
  started_at: string;
  finished_at: string | null;
}

export interface AutomationRunDetail extends AutomationRun {
  logs: { id: number; level: string; message: string; created_at: string }[];
}

export const DELETE_SCOPES = [
  "profile",
  "ai_history",
  "browser_history",
  "automation_history",
  "notifications",
  "surveys",
  "earnings",
  "all",
] as const;
export type DeleteScope = (typeof DELETE_SCOPES)[number];

export interface AppSettings {
  app: { name: string; version: string; env: string };
  security: {
    api_token_set: boolean;
    secret_key_is_default: boolean;
    allowed_hosts: string[];
    cors_origins: string[];
  };
  ai: { configured: boolean; model: string; profile_sharing: boolean };
  browser: { enabled: boolean; headless: boolean; allowed_hosts: string[] };
  scheduler: { enabled: boolean; tick_seconds: number };
  retention_days: number;
  database_revision: string | null;
}

export interface SchedulerStatus {
  enabled: boolean;
  running: boolean;
  tick_seconds: number;
  active_jobs: number;
  running_runs: number;
}

// ---- access token ---------------------------------------------------------
// Optional. When the backend runs with API_TOKEN set, every request must carry it.
// It is kept in this browser's localStorage only and sent as a bearer token.

export const TOKEN_STORAGE_KEY = "survey-hub.api-token";

export function getApiToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setApiToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  else window.localStorage.removeItem(TOKEN_STORAGE_KEY);
}

export function authHeaders(): Record<string, string> {
  const token = getApiToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    cache: "no-store",
    ...init,
    headers: { "Content-Type": "application/json", ...authHeaders(), ...init?.headers },
  });
  if (res.status === 401) {
    throw new ApiError(401, "The backend asks for an access token. Add it under Settings.");
  }
  if (res.status === 204) return undefined as T;
  const body: unknown = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, errorMessage(body, res.status));
  return body as T;
}

export function toQueryString(query: SurveyQuery | Record<string, unknown>): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === null || value === "") continue;
    if (Array.isArray(value)) value.forEach((v) => params.append(key, String(v)));
    else params.set(key, String(value));
  }
  const s = params.toString();
  return s ? `?${s}` : "";
}

export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/health`, { signal, cache: "no-store" });
  // 503 still carries a valid body describing which component is down.
  if (!res.ok && res.status !== 503) {
    throw new Error(`Health check failed with HTTP ${res.status}`);
  }
  return (await res.json()) as HealthResponse;
}

export const api = {
  platforms: (signal?: AbortSignal) => request<Platform[]>("/api/v1/platforms", { signal }),
  surveys: (query: SurveyQuery = {}, signal?: AbortSignal) =>
    request<Page<Survey>>(`/api/v1/surveys${toQueryString(query)}`, { signal }),
  summary: (signal?: AbortSignal) => request<SurveySummary>("/api/v1/surveys/summary", { signal }),
  survey: (id: number, signal?: AbortSignal) =>
    request<Survey>(`/api/v1/surveys/${id}`, { signal }),
  events: (id: number, signal?: AbortSignal) =>
    request<SurveyEvent[]>(`/api/v1/surveys/${id}/events`, { signal }),
  createSurvey: (input: SurveyInput) =>
    request<Survey>("/api/v1/surveys", { method: "POST", body: JSON.stringify(input) }),
  updateSurvey: (id: number, input: Partial<Omit<SurveyInput, "platform_id" | "status">>) =>
    request<Survey>(`/api/v1/surveys/${id}`, { method: "PATCH", body: JSON.stringify(input) }),
  changeStatus: (id: number, status: SurveyStatus, note?: string) =>
    request<Survey>(`/api/v1/surveys/${id}/status`, {
      method: "POST",
      body: JSON.stringify({ status, note: note || null }),
    }),
  profileSettings: (signal?: AbortSignal) =>
    request<ProfileSettings>("/api/v1/profile/settings", { signal }),
  updateProfileSettings: (
    input: Partial<Pick<ProfileSettings, "ai_profile_sharing" | "preferred_language">>,
  ) =>
    request<ProfileSettings>("/api/v1/profile/settings", {
      method: "PATCH",
      body: JSON.stringify(input),
    }),
  facts: (signal?: AbortSignal) => request<ProfileFact[]>("/api/v1/profile/facts", { signal }),
  createFact: (input: FactInput) =>
    request<ProfileFact>("/api/v1/profile/facts", { method: "POST", body: JSON.stringify(input) }),
  updateFact: (id: number, input: Partial<FactInput & { is_active: boolean }>) =>
    request<ProfileFact>(`/api/v1/profile/facts/${id}`, {
      method: "PATCH",
      body: JSON.stringify(input),
    }),
  confirmFact: (id: number) =>
    request<ProfileFact>(`/api/v1/profile/facts/${id}/confirm`, { method: "POST" }),
  deleteFact: (id: number) => request<void>(`/api/v1/profile/facts/${id}`, { method: "DELETE" }),
  assistantStatus: (signal?: AbortSignal) =>
    request<AssistantStatus>("/api/v1/assistant/status", { signal }),
  translate: (text: string) =>
    request<TranslationResult>("/api/v1/assistant/translate", {
      method: "POST",
      body: JSON.stringify({ text }),
    }),
  explain: (input: QuestionInput) =>
    request<ExplanationResult>("/api/v1/assistant/explain", {
      method: "POST",
      body: JSON.stringify(input),
    }),
  classify: (input: QuestionInput) =>
    request<ClassificationResult>("/api/v1/assistant/classify", {
      method: "POST",
      body: JSON.stringify(input),
    }),
  draft: (input: QuestionInput & { categories: QuestionCategory[]; user_notes?: string | null }) =>
    request<DraftResponse>("/api/v1/assistant/draft", {
      method: "POST",
      body: JSON.stringify(input),
    }),
  earnings: (query: { survey_id?: number } = {}, signal?: AbortSignal) =>
    request<Earning[]>(`/api/v1/earnings${toQueryString(query)}`, { signal }),
  earningsSummary: (signal?: AbortSignal) =>
    request<EarningsSummary>("/api/v1/earnings/summary", { signal }),
  createEarning: (input: EarningInput) =>
    request<Earning>("/api/v1/earnings", { method: "POST", body: JSON.stringify(input) }),
  confirmEarning: (id: number) =>
    request<Earning>(`/api/v1/earnings/${id}/confirm`, { method: "POST" }),
  reverseEarning: (id: number) =>
    request<Earning>(`/api/v1/earnings/${id}/reverse`, { method: "POST" }),
  deleteEarning: (id: number) => request<void>(`/api/v1/earnings/${id}`, { method: "DELETE" }),
  transactions: (signal?: AbortSignal) =>
    request<Transaction[]>("/api/v1/transactions", { signal }),
  createTransaction: (input: TransactionInput) =>
    request<Transaction>("/api/v1/transactions", { method: "POST", body: JSON.stringify(input) }),
  updateTransaction: (id: number, input: { status?: TransactionStatus }) =>
    request<Transaction>(`/api/v1/transactions/${id}`, {
      method: "PATCH",
      body: JSON.stringify(input),
    }),
  deleteTransaction: (id: number) =>
    request<void>(`/api/v1/transactions/${id}`, { method: "DELETE" }),
  notifications: (query: { unread?: boolean; limit?: number } = {}, signal?: AbortSignal) =>
    request<AppNotification[]>(`/api/v1/notifications${toQueryString(query)}`, { signal }),
  unreadCount: (signal?: AbortSignal) =>
    request<{ unread: number }>("/api/v1/notifications/unread-count", { signal }),
  markRead: (id: number) =>
    request<AppNotification>(`/api/v1/notifications/${id}/read`, { method: "POST" }),
  markAllRead: () =>
    request<{ unread: number }>("/api/v1/notifications/read-all", { method: "POST" }),
  recentEvents: (limit = 50, signal?: AbortSignal) =>
    request<RecentSurveyEvent[]>(`/api/v1/surveys/events/recent?limit=${limit}`, { signal }),
  deleteSurvey: (id: number) => request<void>(`/api/v1/surveys/${id}`, { method: "DELETE" }),
  browserStatus: (signal?: AbortSignal) =>
    request<BrowserStatus>("/api/v1/browser/status", { signal }),
  browserRuns: (signal?: AbortSignal) => request<BrowserRun[]>("/api/v1/browser/runs", { signal }),
  browserRun: (id: number, signal?: AbortSignal) =>
    request<BrowserRunDetail>(`/api/v1/browser/runs/${id}`, { signal }),
  startBrowserRun: (url: string, surveyId?: number | null) =>
    request<BrowserRun>("/api/v1/browser/runs", {
      method: "POST",
      body: JSON.stringify({ url, survey_id: surveyId ?? null }),
    }),
  cancelBrowserRun: (id: number) =>
    request<BrowserRun>(`/api/v1/browser/runs/${id}/cancel`, { method: "POST" }),
  deleteBrowserRun: (id: number) =>
    request<void>(`/api/v1/browser/runs/${id}`, { method: "DELETE" }),
  decideApproval: (id: number, approve: boolean, selectors?: string[]) =>
    request<BrowserApproval>(`/api/v1/browser/approvals/${id}/${approve ? "approve" : "reject"}`, {
      method: "POST",
      ...(approve && selectors ? { body: JSON.stringify({ selectors }) } : {}),
    }),
  translateRun: (runId: number) =>
    request<PageTranslation>(`/api/v1/browser/runs/${runId}/translate`, { method: "POST" }),
  bestSurveys: (limit = 5, signal?: AbortSignal) =>
    request<Survey[]>(`/api/v1/surveys/best?limit=${limit}`, { signal }),
  integration: (platformId: number, signal?: AbortSignal) =>
    request<PlatformIntegration>(`/api/v1/platforms/${platformId}/integration`, { signal }),
  validatePlatform: (platformId: number) =>
    request<PlatformIntegration>(`/api/v1/platforms/${platformId}/validate`, { method: "POST" }),
  discoverSurveys: (platformId: number) =>
    request<DiscoverResult>(`/api/v1/platforms/${platformId}/discover`, { method: "POST" }),
  updatePlatform: (
    platformId: number,
    input: { integration_mode?: IntegrationMode; is_enabled?: boolean },
  ) =>
    request<Platform>(`/api/v1/platforms/${platformId}`, {
      method: "PATCH",
      body: JSON.stringify(input),
    }),
  importBrowserRun: (runId: number, platformId: number) =>
    request<{ survey_id: number }>(`/api/v1/browser/runs/${runId}/import`, {
      method: "POST",
      body: JSON.stringify({ platform_id: platformId }),
    }),
  schedulerStatus: (signal?: AbortSignal) =>
    request<SchedulerStatus>("/api/v1/automation/status", { signal }),
  automationJobs: (signal?: AbortSignal) =>
    request<AutomationJob[]>("/api/v1/automation/jobs", { signal }),
  updateJob: (
    id: number,
    input: { interval_minutes?: number; timeout_seconds?: number; max_retries?: number },
  ) =>
    request<AutomationJob>(`/api/v1/automation/jobs/${id}`, {
      method: "PATCH",
      body: JSON.stringify(input),
    }),
  jobAction: (id: number, action: "run" | "pause" | "resume") =>
    request<AutomationJob>(`/api/v1/automation/jobs/${id}/${action}`, { method: "POST" }),
  automationRuns: (query: { job_id?: number; limit?: number } = {}, signal?: AbortSignal) =>
    request<AutomationRun[]>(`/api/v1/automation/runs${toQueryString(query)}`, { signal }),
  automationRun: (id: number, signal?: AbortSignal) =>
    request<AutomationRunDetail>(`/api/v1/automation/runs/${id}`, { signal }),
  stopRun: (id: number) =>
    request<AutomationRun>(`/api/v1/automation/runs/${id}/stop`, { method: "POST" }),
  appSettings: (signal?: AbortSignal) => request<AppSettings>("/api/v1/settings", { signal }),
  privacySummary: (signal?: AbortSignal) =>
    request<Record<string, number>>("/api/v1/privacy/summary", { signal }),
  deleteData: (scope: DeleteScope) =>
    request<Record<string, number>>("/api/v1/privacy/delete", {
      method: "POST",
      body: JSON.stringify({ scope, confirm: "DELETE" }),
    }),
  purgeExpired: () => request<Record<string, number>>("/api/v1/privacy/purge", { method: "POST" }),
  /** Downloads everything as one JSON file. Goes through fetch so the token header is sent. */
  exportData: async (): Promise<Blob> => {
    const res = await fetch(`${API_BASE_URL}/api/v1/privacy/export`, {
      cache: "no-store",
      headers: authHeaders(),
    });
    if (!res.ok) throw new ApiError(res.status, `Export failed (HTTP ${res.status})`);
    return res.blob();
  },
};
