/**
 * SAMPLE DATA. Not real.
 *
 * Used only by dashboard cards whose backing feature is not built yet (earnings tracker,
 * automation, notifications). Every component that reads from here must show <SampleBadge />.
 * Delete each export once its real endpoint exists.
 */

export interface SampleEarningsPoint {
  month: string;
  confirmed: number;
  pending: number;
}

export const SAMPLE_CURRENCY = "USD";

export const sampleEarnings: SampleEarningsPoint[] = [
  { month: "Jul", confirmed: 4.5, pending: 1.0 },
  { month: "Aug", confirmed: 6.0, pending: 2.5 },
  { month: "Sep", confirmed: 3.0, pending: 1.5 },
  { month: "Oct", confirmed: 8.25, pending: 0.75 },
  { month: "Nov", confirmed: 5.5, pending: 3.0 },
  { month: "Dec", confirmed: 2.0, pending: 4.0 },
];

export interface SampleActivity {
  id: string;
  workflow: string;
  platform: string;
  result: "succeeded" | "skipped" | "failed";
  at: string;
  detail: string;
}

export const sampleAutomation: SampleActivity[] = [
  {
    id: "a1",
    workflow: "Connection health check",
    platform: "YouGov",
    result: "skipped",
    at: "2026-12-09T05:00:00Z",
    detail: "No verified integration. Manual mode.",
  },
  {
    id: "a2",
    workflow: "Survey availability check",
    platform: "Toluna",
    result: "skipped",
    at: "2026-12-09T04:00:00Z",
    detail: "No verified integration. Manual mode.",
  },
  {
    id: "a3",
    workflow: "Data sync",
    platform: "ySense",
    result: "failed",
    at: "2026-12-08T22:00:00Z",
    detail: "Example failure for layout only.",
  },
];

export interface SampleNotification {
  id: string;
  title: string;
  body: string;
  at: string;
  kind: "info" | "action" | "warning";
}

export const sampleNotifications: SampleNotification[] = [
  {
    id: "n1",
    title: "Approval needed",
    body: "A survey is waiting for your review before you submit it.",
    at: "2026-12-09T05:30:00Z",
    kind: "action",
  },
  {
    id: "n2",
    title: "Reward confirmed",
    body: "A completed survey's reward moved from pending to confirmed.",
    at: "2026-12-08T18:10:00Z",
    kind: "info",
  },
  {
    id: "n3",
    title: "Platform connection issue",
    body: "A platform check failed. Open Platforms for details.",
    at: "2026-12-08T09:45:00Z",
    kind: "warning",
  },
];
