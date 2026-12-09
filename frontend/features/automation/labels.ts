import type { BadgeVariant } from "@/components/ui/badge";
import type { JobRunStatus, WorkflowType } from "@/lib/api";

export const WORKFLOW_LABELS: Record<WorkflowType, string> = {
  survey_discovery: "Survey discovery",
  connection_health_check: "Connection health check",
  survey_availability_check: "Survey availability check",
  data_sync: "Data synchronization",
};

export const RUN_STATUS_LABELS: Record<JobRunStatus, { label: string; variant: BadgeVariant }> = {
  running: { label: "Running", variant: "info" },
  succeeded: { label: "Succeeded", variant: "success" },
  skipped: { label: "Skipped", variant: "outline" },
  failed: { label: "Failed", variant: "danger" },
  timed_out: { label: "Timed out", variant: "danger" },
  cancelled: { label: "Stopped", variant: "outline" },
};

export function formatInterval(minutes: number): string {
  if (minutes % 1440 === 0) return `every ${minutes / 1440} d`;
  if (minutes % 60 === 0) return `every ${minutes / 60} h`;
  return `every ${minutes} min`;
}
