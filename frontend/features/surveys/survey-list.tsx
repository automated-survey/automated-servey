"use client";

import { ChevronLeft, ChevronRight, Plus, Search } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/form";
import { SURVEY_STATUSES, api } from "@/lib/api";
import { STATUS_LABELS } from "@/lib/format";
import { useApi } from "@/lib/use-api";

import { parseSurveyQuery, withParams } from "./query-params";
import { SurveyTable } from "./survey-table";

const SORT_OPTIONS = [
  { value: "discovered_at:desc", label: "Newest first" },
  { value: "discovered_at:asc", label: "Oldest first" },
  { value: "reward_per_minute:desc", label: "Best reward per minute" },
  { value: "estimated_reward:desc", label: "Highest reward" },
  { value: "estimated_duration_minutes:asc", label: "Shortest" },
  { value: "expires_at:asc", label: "Expiring soon" },
  { value: "title:asc", label: "Title A–Z" },
];

export function SurveyList() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const query = useMemo(() => parseSurveyQuery(searchParams), [searchParams]);
  const key = searchParams.toString();

  const platforms = useApi((signal) => api.platforms(signal), []);
  const { state, reload } = useApi((signal) => api.surveys(query, signal), [key]);

  // Search box: local state, pushed to the URL after a short pause.
  const [text, setText] = useState(query.q ?? "");
  useEffect(() => {
    const t = setTimeout(() => {
      if ((query.q ?? "") !== text.trim()) {
        router.replace(`${pathname}?${withParams(searchParams, { q: text.trim() })}`);
      }
    }, 300);
    return () => clearTimeout(t);
  }, [text, query.q, pathname, router, searchParams]);

  const setParam = (updates: Record<string, string | null>) =>
    router.replace(`${pathname}?${withParams(searchParams, updates)}`);

  const hasFilters = Boolean(query.q || query.status || query.platform_id);

  return (
    <Card>
      <CardContent className="flex flex-col gap-4 pt-5">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative min-w-48 flex-1">
            <Search className="text-muted-foreground pointer-events-none absolute top-2.5 left-2.5 size-4" />
            <Input
              aria-label="Search surveys"
              placeholder="Search title, description or ID"
              className="pl-8"
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
          </div>
          <Select
            aria-label="Filter by platform"
            className="w-auto"
            value={query.platform_id?.[0] ?? ""}
            onChange={(e) => setParam({ platform_id: e.target.value || null })}
          >
            <option value="">All platforms</option>
            {platforms.state.kind === "ready" &&
              platforms.state.data.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
          </Select>
          <Select
            aria-label="Filter by status"
            className="w-auto"
            value={query.status?.[0] ?? ""}
            onChange={(e) => setParam({ status: e.target.value || null })}
          >
            <option value="">All statuses</option>
            {SURVEY_STATUSES.map((s) => (
              <option key={s} value={s}>
                {STATUS_LABELS[s]}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Sort"
            className="w-auto"
            value={`${query.sort}:${query.order}`}
            onChange={(e) => {
              const [sort, order] = e.target.value.split(":");
              setParam({ sort: sort ?? null, order: order ?? null });
            }}
          >
            {SORT_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </Select>
          <Link href="/surveys/new" className={buttonVariants()}>
            <Plus className="size-4" aria-hidden /> Add survey
          </Link>
        </div>

        {state.kind === "loading" && <LoadingState label="Loading surveys…" />}
        {state.kind === "error" && <ErrorState message={state.message} onRetry={reload} />}
        {state.kind === "ready" && state.data.total === 0 && (
          <EmptyState
            title={hasFilters ? "No surveys match these filters" : "No surveys yet"}
            description={
              hasFilters
                ? "Try a different search or clear the filters."
                : "Add a survey by hand to start tracking it."
            }
            action={
              hasFilters ? (
                <Button variant="outline" onClick={() => router.replace(pathname)}>
                  Clear filters
                </Button>
              ) : (
                <Link href="/surveys/new" className={buttonVariants()}>
                  Add survey
                </Link>
              )
            }
          />
        )}
        {state.kind === "ready" && state.data.total > 0 && (
          <>
            <SurveyTable surveys={state.data.items} />
            <nav
              aria-label="Pagination"
              className="text-muted-foreground flex items-center justify-between text-sm"
            >
              <span>
                {state.data.total} survey{state.data.total === 1 ? "" : "s"} · page{" "}
                {state.data.page} of {state.data.pages}
              </span>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={state.data.page <= 1}
                  onClick={() => setParam({ page: String(state.data.page - 1) })}
                >
                  <ChevronLeft className="size-4" aria-hidden /> Previous
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={state.data.page >= state.data.pages}
                  onClick={() => setParam({ page: String(state.data.page + 1) })}
                >
                  Next <ChevronRight className="size-4" aria-hidden />
                </Button>
              </div>
            </nav>
          </>
        )}
      </CardContent>
    </Card>
  );
}
