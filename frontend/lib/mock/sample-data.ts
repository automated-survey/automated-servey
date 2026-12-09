/**
 * SAMPLE DATA. Not real.
 *
 * Used only by the dashboard automation card until the workflow scheduler exists.
 * Every component that reads from here must show <SampleBadge />.
 * Delete each export once its real endpoint exists.
 */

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
