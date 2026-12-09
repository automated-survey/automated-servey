import type { LucideIcon } from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

/**
 * `value` is null when there is no data yet: shown as a dash, never as zero.
 * `loading` shows a skeleton instead of the value.
 */
export function StatCard({
  label,
  value,
  hint,
  emptyHint = "No data yet",
  icon: Icon,
  loading = false,
}: {
  label: string;
  value: string | null;
  hint?: string;
  emptyHint?: string;
  icon: LucideIcon;
  loading?: boolean;
}) {
  return (
    <Card>
      <CardHeader className="flex-row items-center justify-between">
        <CardTitle>{label}</CardTitle>
        <Icon className="text-muted-foreground size-4" aria-hidden />
      </CardHeader>
      <CardContent>
        {loading ? (
          <div className="bg-accent h-8 w-16 animate-pulse rounded" aria-label="Loading" />
        ) : (
          <p className="text-2xl font-semibold tabular-nums" aria-label={value ?? emptyHint}>
            {value ?? "—"}
          </p>
        )}
        <p className="text-muted-foreground mt-1 text-xs">
          {loading ? " " : value === null ? emptyHint : hint}
        </p>
      </CardContent>
    </Card>
  );
}
