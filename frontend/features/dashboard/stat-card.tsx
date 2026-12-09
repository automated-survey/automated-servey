import type { LucideIcon } from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

/** `value` is null when there is no data yet. Missing is never shown as zero. */
export function StatCard({
  label,
  value,
  hint,
  icon: Icon,
}: {
  label: string;
  value: string | null;
  hint?: string;
  icon: LucideIcon;
}) {
  return (
    <Card>
      <CardHeader className="flex-row items-center justify-between">
        <CardTitle>{label}</CardTitle>
        <Icon className="text-muted-foreground size-4" aria-hidden />
      </CardHeader>
      <CardContent>
        <p className="text-2xl font-semibold tabular-nums" aria-label={value ?? "No data yet"}>
          {value ?? "—"}
        </p>
        <p className="text-muted-foreground mt-1 text-xs">
          {value === null ? "No data yet" : hint}
        </p>
      </CardContent>
    </Card>
  );
}
