"use client";

import { api } from "@/lib/api";
import { useApi } from "@/lib/use-api";

import { AutomationActivity, Notifications } from "./activity-feeds";
import { EarningsChart } from "./earnings-chart";
import { PlatformStatus } from "./platform-status";
import { RecentSurveys } from "./recent-surveys";
import { SummaryCards } from "./summary-cards";
import { SystemStatus } from "./system-status";

export function Dashboard() {
  const summary = useApi((signal) => api.summary(signal), []);
  return (
    <div className="flex flex-col gap-4">
      <SummaryCards state={summary.state} onRetry={summary.reload} />
      <div className="grid gap-4 lg:grid-cols-3">
        <RecentSurveys />
        <PlatformStatus />
        <EarningsChart />
        <SystemStatus />
        <AutomationActivity />
        <Notifications />
      </div>
    </div>
  );
}
