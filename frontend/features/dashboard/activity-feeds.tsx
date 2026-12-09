"use client";

import Link from "next/link";

import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { RUN_STATUS_LABELS, WORKFLOW_LABELS } from "@/features/automation/labels";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/use-api";

export function AutomationActivity() {
  const { state, reload } = useApi((s) => api.automationRuns({ limit: 5 }, s), []);
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-foreground">Automation activity</CardTitle>
        <CardDescription>
          <Link href="/automation" className="hover:underline">
            Open Automation Center
          </Link>
        </CardDescription>
      </CardHeader>
      <CardContent>
        {state.kind === "loading" && <LoadingState />}
        {state.kind === "error" && <ErrorState message={state.message} onRetry={reload} />}
        {state.kind === "ready" && state.data.length === 0 && (
          <EmptyState title="No workflow runs yet" />
        )}
        {state.kind === "ready" && state.data.length > 0 && (
          <ul className="flex flex-col gap-3 text-sm">
            {state.data.map((r) => (
              <li key={r.id} className="flex flex-col gap-0.5">
                <div className="flex items-center justify-between gap-2">
                  <Link href={`/automation?run=${r.id}`} className="hover:underline">
                    {WORKFLOW_LABELS[r.workflow_type]} ·{" "}
                    <span className="text-muted-foreground">{r.platform_name}</span>
                  </Link>
                  <Badge variant={RUN_STATUS_LABELS[r.status].variant}>
                    {RUN_STATUS_LABELS[r.status].label}
                  </Badge>
                </div>
                <span className="text-muted-foreground text-xs">
                  {formatDate(r.started_at, true)}
                  {r.summary ? ` · ${r.summary}` : ""}
                </span>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
