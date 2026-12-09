import { Badge } from "@/components/ui/badge";
import type { IntegrationMode } from "@/lib/api";
import { MODE_LABELS } from "@/lib/format";

export function ModeBadge({ mode }: { mode: IntegrationMode }) {
  return <Badge variant={mode === "manual" ? "outline" : "info"}>{MODE_LABELS[mode]}</Badge>;
}
