"use client";

import { useState } from "react";

import { EmptyState } from "@/components/states";
import { Select } from "@/components/ui/form";
import type { MonthPoint } from "@/lib/api";
import { formatMoney } from "@/lib/format";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function monthLabel(ym: string): string {
  const [y, m] = ym.split("-");
  return `${MONTHS[Number(m) - 1] ?? m} ${y?.slice(2)}`;
}

/** Stacked bars: confirmed (solid) + pending (light), one currency at a time. */
export function EarningsChart({ monthly }: { monthly: MonthPoint[] }) {
  const currencies = [...new Set(monthly.map((p) => p.currency))];
  const [picked, setPicked] = useState<string | null>(null);
  const currency = picked && currencies.includes(picked) ? picked : (currencies[0] ?? null);

  if (!currency) {
    return (
      <EmptyState
        title="No rewards recorded yet"
        description="Record a reward on a completed survey to see it here."
      />
    );
  }
  const points = monthly.filter((p) => p.currency === currency);
  const total = (p: MonthPoint) => Number(p.confirmed) + Number(p.pending);
  const max = Math.max(...points.map(total), 0.01);

  return (
    <figure>
      {currencies.length > 1 && (
        <Select
          aria-label="Currency"
          className="mb-3 w-auto"
          value={currency}
          onChange={(e) => setPicked(e.target.value)}
        >
          {currencies.map((c) => (
            <option key={c}>{c}</option>
          ))}
        </Select>
      )}
      <div className="flex h-40 gap-3" role="img" aria-label={`Rewards per month in ${currency}`}>
        {points.map((p) => (
          <div key={p.month} className="flex h-full flex-1 flex-col items-center gap-1">
            <div className="flex w-full flex-1 items-end justify-center">
              <div
                className="flex w-full max-w-10 flex-col overflow-hidden rounded-sm"
                style={{ height: `${(total(p) / max) * 100}%` }}
                title={`${monthLabel(p.month)}: ${formatMoney(p.confirmed, currency)} confirmed, ${formatMoney(p.pending, currency)} pending`}
              >
                <div className="bg-primary/35" style={{ flexGrow: Number(p.pending) }} />
                <div className="bg-primary" style={{ flexGrow: Number(p.confirmed) }} />
              </div>
            </div>
            <span className="text-muted-foreground text-xs whitespace-nowrap">
              {monthLabel(p.month)}
            </span>
          </div>
        ))}
      </div>
      <figcaption className="text-muted-foreground mt-3 flex gap-4 text-xs">
        <span className="flex items-center gap-1.5">
          <span className="bg-primary size-2.5 rounded-sm" /> Confirmed
        </span>
        <span className="flex items-center gap-1.5">
          <span className="bg-primary/35 size-2.5 rounded-sm" /> Pending
        </span>
      </figcaption>
    </figure>
  );
}
