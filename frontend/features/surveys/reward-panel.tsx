"use client";

import { Check } from "lucide-react";
import { type FormEvent, useState } from "react";

import { LoadingState } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/form";
import { EarningBadge } from "@/features/earnings/badges";
import { type Survey, api } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { useApi } from "@/lib/use-api";

/** Reward record for one survey. Only shown once the survey is completed (or later rejected). */
export function RewardPanel({ survey, onChanged }: { survey: Survey; onChanged?: () => void }) {
  const earnings = useApi((s) => api.earnings({ survey_id: survey.id }, s), [survey.id]);
  const [amount, setAmount] = useState(survey.estimated_reward ?? "");
  const [currency, setCurrency] = useState(survey.reward_currency ?? "USD");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (survey.status !== "completed" && survey.status !== "rejected") return null;

  const act = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await fn();
      earnings.reload();
      onChanged?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  async function record(e: FormEvent) {
    e.preventDefault();
    if (!/^\d+(\.\d{1,2})?$/.test(amount.trim()) || !currency.trim()) {
      setError("Enter the amount the platform shows, and a currency.");
      return;
    }
    await act(() =>
      api.createEarning({
        survey_id: survey.id,
        amount: amount.trim(),
        currency: currency.trim(),
        status: "pending",
      }),
    );
  }

  const existing = earnings.state.kind === "ready" ? earnings.state.data[0] : undefined;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-foreground">Reward</CardTitle>
        <CardDescription>Pending until the platform credits it. Then confirm it.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3 text-sm">
        {earnings.state.kind === "loading" && <LoadingState />}
        {earnings.state.kind === "ready" && existing && (
          <div className="flex flex-wrap items-center gap-3">
            <span className="text-lg font-semibold tabular-nums">
              {formatMoney(existing.amount, existing.currency)}
            </span>
            <EarningBadge status={existing.status} />
            {existing.confirmed_at && (
              <span className="text-muted-foreground">
                confirmed {formatDate(existing.confirmed_at)}
              </span>
            )}
            {existing.status === "pending" && (
              <Button
                size="sm"
                variant="outline"
                disabled={busy}
                onClick={() => void act(() => api.confirmEarning(existing.id))}
              >
                <Check className="size-4" aria-hidden /> Confirm credited
              </Button>
            )}
          </div>
        )}
        {earnings.state.kind === "ready" && !existing && survey.status === "completed" && (
          <form onSubmit={record} className="flex flex-wrap items-end gap-2" noValidate>
            <Input
              aria-label="Reward amount"
              className="w-28"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />
            <Input
              aria-label="Reward currency"
              className="w-24"
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
            />
            <Button type="submit" size="sm" disabled={busy}>
              Record as pending
            </Button>
          </form>
        )}
        {error && (
          <p role="alert" className="text-red-400">
            {error}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
