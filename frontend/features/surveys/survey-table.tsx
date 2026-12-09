import Link from "next/link";

import type { Survey } from "@/lib/api";
import { formatDate, formatDuration, formatMoney, formatRate } from "@/lib/format";

import { StatusBadge } from "./status-badge";

export function SurveyTable({
  surveys,
  compact = false,
}: {
  surveys: Survey[];
  compact?: boolean;
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-border text-muted-foreground border-b text-left text-xs">
            <th className="py-2 pr-4 font-medium">Survey</th>
            <th className="py-2 pr-4 font-medium">Status</th>
            <th className="py-2 pr-4 text-right font-medium">Est. reward</th>
            {!compact && <th className="py-2 pr-4 text-right font-medium">Duration</th>}
            {!compact && <th className="py-2 pr-4 text-right font-medium">Per minute</th>}
            {!compact && <th className="py-2 font-medium">Discovered</th>}
          </tr>
        </thead>
        <tbody className="divide-border divide-y">
          {surveys.map((s) => (
            <tr key={s.id} className="hover:bg-accent/40">
              <td className="py-2.5 pr-4">
                <Link href={`/surveys/${s.id}`} className="font-medium hover:underline">
                  {s.title}
                </Link>
                <p className="text-muted-foreground text-xs">{s.platform.name}</p>
              </td>
              <td className="py-2.5 pr-4">
                <StatusBadge status={s.status} />
              </td>
              <td className="py-2.5 pr-4 text-right tabular-nums">
                {formatMoney(s.estimated_reward, s.reward_currency)}
              </td>
              {!compact && (
                <td className="py-2.5 pr-4 text-right tabular-nums">
                  {formatDuration(s.estimated_duration_minutes)}
                </td>
              )}
              {!compact && (
                <td className="py-2.5 pr-4 text-right whitespace-nowrap tabular-nums">
                  {formatRate(s.reward_per_minute, s.reward_currency)}
                </td>
              )}
              {!compact && (
                <td className="text-muted-foreground py-2.5 whitespace-nowrap">
                  {formatDate(s.discovered_at)}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
