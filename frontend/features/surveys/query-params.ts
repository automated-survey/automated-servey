import { SURVEY_STATUSES, type SurveyQuery, type SurveySort, type SurveyStatus } from "@/lib/api";

const SORTS: SurveySort[] = [
  "discovered_at",
  "estimated_reward",
  "estimated_duration_minutes",
  "expires_at",
  "title",
  "updated_at",
];

export const PAGE_SIZE = 20;

/** Parse the surveys page URL into an API query. Unknown values are dropped. */
export function parseSurveyQuery(params: URLSearchParams): SurveyQuery {
  const status = params
    .getAll("status")
    .filter((s): s is SurveyStatus => (SURVEY_STATUSES as readonly string[]).includes(s));
  const platform_id = params
    .getAll("platform_id")
    .map(Number)
    .filter((n) => Number.isInteger(n) && n > 0);
  const sort = params.get("sort");
  const order = params.get("order");
  const page = Number(params.get("page") ?? "1");
  return {
    q: params.get("q")?.trim() || undefined,
    status: status.length ? status : undefined,
    platform_id: platform_id.length ? platform_id : undefined,
    sort: SORTS.includes(sort as SurveySort) ? (sort as SurveySort) : "discovered_at",
    order: order === "asc" ? "asc" : "desc",
    page: Number.isInteger(page) && page > 0 ? page : 1,
    page_size: PAGE_SIZE,
  };
}

/** Return a new URLSearchParams with `updates` applied. Changing a filter resets to page 1. */
export function withParams(
  current: URLSearchParams,
  updates: Record<string, string | null>,
): URLSearchParams {
  const next = new URLSearchParams(current);
  for (const [key, value] of Object.entries(updates)) {
    if (value === null || value === "") next.delete(key);
    else next.set(key, value);
  }
  if (!("page" in updates)) next.delete("page");
  return next;
}
