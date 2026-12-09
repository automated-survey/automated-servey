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
  source: string;
  last_confirmed_at: string;
  created_at: string;
  updated_at: string;
}

export type FactInput = Pick<
  ProfileFact,
  "category" | "label" | "value" | "share_with_ai" | "is_sensitive"
>;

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

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    cache: "no-store",
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (res.status === 204) return undefined as T;
  const body: unknown = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, errorMessage(body, res.status));
  return body as T;
}

export function toQueryString(query: SurveyQuery): string {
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
  deleteSurvey: (id: number) => request<void>(`/api/v1/surveys/${id}`, { method: "DELETE" }),
};
