import { Badge } from "@/components/ui/badge";
import type { SurveyStatus } from "@/lib/api";
import { STATUS_LABELS, STATUS_VARIANTS } from "@/lib/format";

export function StatusBadge({ status }: { status: SurveyStatus }) {
  return <Badge variant={STATUS_VARIANTS[status]}>{STATUS_LABELS[status]}</Badge>;
}
