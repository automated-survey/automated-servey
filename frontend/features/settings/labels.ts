import type { DeleteScope } from "@/lib/api";

export const SCOPE_LABELS: Record<DeleteScope, { label: string; detail: string }> = {
  profile: {
    label: "My Profile",
    detail: "All profile facts. AI profile sharing is switched off.",
  },
  ai_history: {
    label: "AI usage history",
    detail: "Records of AI requests (no answers are kept).",
  },
  browser_history: {
    label: "Browser Assistant history",
    detail: "Finished runs, their logs and the page details they captured.",
  },
  automation_history: { label: "Automation history", detail: "Finished workflow runs and logs." },
  notifications: { label: "Notifications", detail: "Every notification, read or not." },
  surveys: {
    label: "Surveys",
    detail: "Every survey and its status history. Rewards stay, without the survey link.",
  },
  earnings: { label: "Earnings", detail: "Every reward and transaction." },
  all: { label: "Everything", detail: "All of the above. Platforms and app settings stay." },
};

export const COUNT_LABELS: Record<string, string> = {
  profile_facts: "Profile facts",
  surveys: "Surveys",
  survey_events: "Survey history entries",
  earnings: "Rewards",
  transactions: "Transactions",
  notifications: "Notifications",
  ai_interactions: "AI usage records",
  browser_runs: "Browser runs",
  browser_approvals: "Browser approvals",
  browser_run_logs: "Browser log lines",
  automation_runs: "Workflow runs",
  automation_logs: "Workflow log lines",
};

/** Turns a `{table: count}` result into one readable sentence. */
export function describeCounts(counts: Record<string, number>): string {
  const parts = Object.entries(counts)
    .filter(([, n]) => n > 0)
    .map(([key, n]) => `${n} ${(COUNT_LABELS[key] ?? key.replaceAll("_", " ")).toLowerCase()}`);
  return parts.length ? `Removed ${parts.join(", ")}.` : "Nothing to remove.";
}
