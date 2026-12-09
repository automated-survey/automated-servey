"use client";

import Link from "next/link";

import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { formatDuration, formatMoney, formatRate } from "@/lib/format";
import { useApi } from "@/lib/use-api";

/** Open surveys ranked by reward per estimated minute, so the best ones get opened first. */
export function BestSurveys() {
  const { state, reload } = useApi((signal) => api.bestSurveys(5, signal), []);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-foreground">Best surveys to take now</CardTitle>
        <CardDescription>Open surveys with the most reward per minute.</CardDescription>
      </CardHeader>
      <CardContent>
        {state.kind === "loading" && <LoadingState />}
        {state.kind === "error" && <ErrorState message={state.message} onRetry={reload} />}
        {state.kind === "ready" &&
          (state.data.length === 0 ? (
            <EmptyState
              title="Nothing to rank yet"
              description="Open surveys need a reward and an estimated time to be ranked."
            />
          ) : (
            <ol className="flex flex-col gap-2 text-sm">
              {state.data.map((s, i) => (
                <li key={s.id} className="flex items-baseline gap-3">
                  <span className="text-muted-foreground w-4 tabular-nums">{i + 1}</span>
                  <div className="min-w-0 flex-1">
                    <Link href={`/surveys/${s.id}`} className="font-medium hover:underline">
                      {s.title}
                    </Link>
                    <p className="text-muted-foreground text-xs">
                      {s.platform.name} · {formatMoney(s.estimated_reward, s.reward_currency)} ·{" "}
                      {formatDuration(s.estimated_duration_minutes)}
                    </p>
                  </div>
                  <span className="font-medium whitespace-nowrap tabular-nums">
                    {formatRate(s.reward_per_minute, s.reward_currency)}
                  </span>
                </li>
              ))}
            </ol>
          ))}
        <p className="text-muted-foreground mt-3 text-xs">
          Each rate is in the survey&apos;s own currency. Points and money are not converted.
        </p>
      </CardContent>
    </Card>
  );
}
