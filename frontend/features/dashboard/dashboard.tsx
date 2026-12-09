"use client";

import Link from "next/link";

import { ErrorState, LoadingState } from "@/components/states";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EarningsChart } from "@/features/earnings/earnings-chart";
import { NotificationList } from "@/features/notifications/notification-list";
import { api } from "@/lib/api";
import { useApi } from "@/lib/use-api";

import { AutomationActivity } from "./activity-feeds";
import { BestSurveys } from "./best-surveys";
import { PlatformStatus } from "./platform-status";
import { RecentSurveys } from "./recent-surveys";
import { SummaryCards } from "./summary-cards";
import { SystemStatus } from "./system-status";

export function Dashboard() {
  const summary = useApi((signal) => api.summary(signal), []);
  const earnings = useApi((signal) => api.earningsSummary(signal), []);
  const totals = earnings.state.kind === "ready" ? earnings.state.data.totals : null;

  return (
    <div className="flex flex-col gap-4">
      <SummaryCards state={summary.state} onRetry={summary.reload} rewards={totals} />
      <div className="grid gap-4 lg:grid-cols-3">
        <RecentSurveys />
        <BestSurveys />
        <PlatformStatus />
        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Rewards by month</CardTitle>
            <CardDescription>
              <Link href="/earnings" className="hover:underline">
                Open earnings
              </Link>
            </CardDescription>
          </CardHeader>
          <CardContent>
            {earnings.state.kind === "loading" && <LoadingState />}
            {earnings.state.kind === "error" && (
              <ErrorState message={earnings.state.message} onRetry={earnings.reload} />
            )}
            {earnings.state.kind === "ready" && (
              <EarningsChart monthly={earnings.state.data.monthly} />
            )}
          </CardContent>
        </Card>
        <SystemStatus />
        <AutomationActivity />
        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Notifications</CardTitle>
            <CardDescription>Things that need your attention.</CardDescription>
          </CardHeader>
          <CardContent>
            <NotificationList limit={6} compact />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
