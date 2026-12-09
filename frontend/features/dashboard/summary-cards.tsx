"use client";

import { BadgeCheck, CheckCircle2, Clock, Hourglass, ListChecks, Wallet } from "lucide-react";

import { ErrorState } from "@/components/states";
import type { CurrencyTotals, SurveySummary } from "@/lib/api";
import { formatTotals } from "@/lib/format";
import type { ApiState } from "@/lib/use-api";

import { StatCard } from "./stat-card";

function pick(totals: CurrencyTotals[] | null, key: "pending" | "confirmed") {
  if (!totals) return null;
  return formatTotals(
    totals
      .filter((t) => Number(t[key]) !== 0)
      .map((t) => ({ currency: t.currency, amount: t[key] })),
  );
}

export function SummaryCards({
  state,
  onRetry,
  rewards,
}: {
  state: ApiState<SurveySummary>;
  onRetry: () => void;
  /** Per-currency reward totals; null while loading or if the earnings call failed. */
  rewards: CurrencyTotals[] | null;
}) {
  if (state.kind === "error") return <ErrorState message={state.message} onRetry={onRetry} />;
  const loading = state.kind === "loading";
  const s = state.kind === "ready" ? state.data : null;
  const open = s ? s.by_status.discovered + s.by_status.available : 0;
  const active = s ? s.by_status.in_progress + s.by_status.awaiting_user_review : 0;
  const hasSurveys = (s?.total ?? 0) > 0;

  return (
    <section
      aria-label="Key figures"
      className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6"
    >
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
      <StatCard
        label="Pending rewards"
        loading={rewards === null && loading}
        value={pick(rewards, "pending")}
        hint="Recorded, not yet confirmed"
        emptyHint="Nothing pending"
        icon={Hourglass}
      />
      <StatCard
        label="Confirmed rewards"
        loading={rewards === null && loading}
        value={pick(rewards, "confirmed")}
        hint="Credited by the platform"
        emptyHint="No confirmed rewards yet"
        icon={BadgeCheck}
      />
    </section>
  );
}
