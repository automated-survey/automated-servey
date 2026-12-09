import type { BadgeVariant } from "@/components/ui/badge";
import type { CurrencyAmount, IntegrationMode, QuestionCategory, SurveyStatus } from "@/lib/api";

export const STATUS_LABELS: Record<SurveyStatus, string> = {
  discovered: "Discovered",
  available: "Available",
  in_progress: "In progress",
  awaiting_user_review: "Awaiting review",
  completed: "Completed",
  rejected: "Rejected",
  expired: "Expired",
  unavailable: "Unavailable",
};

export const STATUS_VARIANTS: Record<SurveyStatus, BadgeVariant> = {
  discovered: "outline",
  available: "info",
  in_progress: "warning",
  awaiting_user_review: "warning",
  completed: "success",
  rejected: "danger",
  expired: "default",
  unavailable: "default",
};

export const MODE_LABELS: Record<IntegrationMode, string> = {
  official_api: "Official API",
  authorized_web: "Authorized web",
  user_assisted: "User-assisted",
  manual: "Manual entry",
};

/** Missing values render as an em dash, never as zero. */
export const MISSING = "—";

export function formatMoney(amount: string | null, currency: string | null): string {
  if (amount === null || currency === null) return MISSING;
  const n = Number(amount);
  if (!Number.isFinite(n)) return MISSING;
  try {
    return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(n);
  } catch {
    // Not an ISO currency (e.g. "POINTS"): show the raw code.
    return `${n.toLocaleString("en-US", { maximumFractionDigits: 2 })} ${currency}`;
  }
}

/** "0.10 USD/min". Shown in the survey's own currency; never converted. */
export function formatRate(rate: string | null | undefined, currency: string | null): string {
  if (rate == null || currency === null) return MISSING;
  const n = Number(rate);
  if (!Number.isFinite(n)) return MISSING;
  const digits = n >= 1 ? 2 : n >= 0.01 ? 3 : 4;
  return `${n.toLocaleString("en-US", { maximumFractionDigits: digits })} ${currency}/min`;
}

export function formatTotals(totals: CurrencyAmount[]): string | null {
  if (totals.length === 0) return null;
  return totals.map((t) => formatMoney(t.amount, t.currency)).join(" + ");
}

export function formatDuration(minutes: number | null): string {
  if (minutes === null) return MISSING;
  if (minutes < 60) return `${minutes} min`;
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return m ? `${h} h ${m} min` : `${h} h`;
}

export function formatDate(iso: string | null, withTime = false): string {
  if (!iso) return MISSING;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return MISSING;
  return d.toLocaleString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}),
  });
}

export const CATEGORY_LABELS: Record<QuestionCategory, string> = {
  demographics: "Demographics",
  shopping_behavior: "Shopping behavior",
  product_preferences: "Product preferences",
  brand_awareness: "Brand awareness",
  lifestyle: "Lifestyle",
  personal_opinions: "Personal opinions",
  employment: "Employment",
  household: "Household",
  sensitive: "Sensitive",
  eligibility: "Eligibility",
};
