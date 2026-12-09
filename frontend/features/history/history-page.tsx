"use client";

import Link from "next/link";

import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { NotificationList } from "@/features/notifications/notification-list";
import { StatusBadge } from "@/features/surveys/status-badge";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/use-api";

export function HistoryPage() {
  const events = useApi((s) => api.recentEvents(100, s), []);
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <Card className="lg:col-span-2">
        <CardHeader>
          <CardTitle className="text-foreground">Survey activity</CardTitle>
        </CardHeader>
        <CardContent>
          {events.state.kind === "loading" && <LoadingState />}
          {events.state.kind === "error" && (
            <ErrorState message={events.state.message} onRetry={events.reload} />
          )}
          {events.state.kind === "ready" &&
            (events.state.data.length === 0 ? (
              <EmptyState title="No activity yet" />
            ) : (
              <ol className="flex flex-col gap-3 text-sm">
                {events.state.data.map((e) => (
                  <li key={e.id} className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <span className="text-muted-foreground w-36 shrink-0 tabular-nums">
                      {formatDate(e.created_at, true)}
                    </span>
                    <Link href={`/surveys/${e.survey_id}`} className="font-medium hover:underline">
                      {e.survey_title}
                    </Link>
                    <span className="text-muted-foreground">{e.platform_name}</span>
                    <span className="flex items-center gap-1.5">
                      {e.from_status && (
                        <>
                          <StatusBadge status={e.from_status} />
                          <span aria-hidden>→</span>
                        </>
                      )}
                      <StatusBadge status={e.to_status} />
                    </span>
                    {e.note && <span className="text-muted-foreground">{e.note}</span>}
                  </li>
                ))}
              </ol>
            ))}
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle className="text-foreground">Notifications</CardTitle>
        </CardHeader>
        <CardContent>
          <NotificationList limit={100} />
        </CardContent>
      </Card>
    </div>
  );
}
