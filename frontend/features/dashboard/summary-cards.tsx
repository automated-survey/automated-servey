"use client";

import { CheckCircle2, Clock, ListChecks, Plug, Wallet } from "lucide-react";

import { ErrorState } from "@/components/states";
import type { SurveySummary } from "@/lib/api";
import { formatTotals } from "@/lib/format";
import type { ApiState } from "@/lib/use-api";

import { StatCard } from "./stat-card";

export function SummaryCards({
  state,
  onRetry,
}: {
  state: ApiState<SurveySummary>;
  onRetry: () => void;
}) {
  if (state.kind === "error") return <ErrorState message={state.message} onRetry={onRetry} />;
  const loading = state.kind === "loading";
  const s = state.kind === "ready" ? state.data : null;
  const open = s ? s.by_status.discovered + s.by_status.available : 0;
  const active = s ? s.by_status.in_progress + s.by_status.awaiting_user_review : 0;
  const hasSurveys = (s?.total ?? 0) > 0;

  return (
    <section aria-label="Key figures" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
      <StatCard
        label="Platforms"
        loading={loading}
        value={s ? String(s.platforms) : null}
        hint="Manual entry for now"
        icon={Plug}
      />
      <StatCard
        label="Available surveys"
        loading={loading}
        value={hasSurveys ? String(open) : null}
        hint="Discovered or available"
        emptyHint="Add a survey to start"
        icon={ListChecks}
      />
      <StatCard
        label="In progress"
        loading={loading}
        value={hasSurveys ? String(active) : null}
        hint="Including awaiting your review"
        icon={Clock}
      />
      <StatCard
        label="Completed"
        loading={loading}
        value={hasSurveys ? String(s?.by_status.completed ?? 0) : null}
        hint={s ? `${s.by_status.rejected} rejected` : undefined}
        icon={CheckCircle2}
      />
      <StatCard
        label="Est. rewards, open"
        loading={loading}
        value={s ? formatTotals(s.open_estimated_rewards) : null}
        hint="Estimates only, not income"
        emptyHint="No reward amounts recorded"
        icon={Wallet}
      />
    </section>
  );
}
