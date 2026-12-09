"use client";

import { Check, Trash2, Undo2 } from "lucide-react";
import Link from "next/link";
import { type FormEvent, useState } from "react";

import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, Input, Select } from "@/components/ui/form";
import { type CurrencyTotals, type EarningStatus, type TransactionType, api } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { useApi } from "@/lib/use-api";

import { EarningBadge, TxBadge } from "./badges";
import { EarningsChart } from "./earnings-chart";

const AMOUNT_RE = /^-?\d+(\.\d{1,2})?$/;

function TotalsCard({ t }: { t: CurrencyTotals }) {
  const row = (label: string, value: string | null, strong = false) => (
    <div className="flex justify-between">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className={strong ? "font-semibold" : ""}>{value}</dd>
    </div>
  );
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-foreground">{t.currency}</CardTitle>
      </CardHeader>
      <CardContent>
        <dl className="flex flex-col gap-1 text-sm tabular-nums">
          {row("Confirmed", formatMoney(t.confirmed, t.currency), true)}
          {row("Pending", formatMoney(t.pending, t.currency))}
          {Number(t.reversed) > 0 && row("Reversed", formatMoney(t.reversed, t.currency))}
          {row("Paid out", formatMoney(t.paid_out, t.currency))}
          {Number(t.adjustments) !== 0 &&
            row("Adjustments", formatMoney(t.adjustments, t.currency))}
          {row("Balance", formatMoney(t.balance, t.currency), true)}
          {row("Per hour", t.per_hour ? `${formatMoney(t.per_hour, t.currency)} / h` : "—")}
        </dl>
        {!t.per_hour && (
          <p className="text-muted-foreground mt-2 text-xs">
            Log time spent on completed surveys to see earnings per hour.
          </p>
        )}
      </CardContent>
    </Card>
  );
}

function useMutation() {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<unknown>, after: () => void) => {
    setBusy(true);
    setError(null);
    try {
      await fn();
      after();
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      return false;
    } finally {
      setBusy(false);
    }
  };
  return { error, busy, run };
}

function AddEarning({ onDone }: { onDone: () => void }) {
  const platforms = useApi((s) => api.platforms(s), []);
  const [v, setV] = useState({
    platform_id: "",
    amount: "",
    currency: "USD",
    status: "pending" as EarningStatus,
    note: "",
  });
  const m = useMutation();

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!v.platform_id)
      return void m.run(
        async () => Promise.reject(new Error("Choose a platform.")),
        () => {},
      );
    if (!AMOUNT_RE.test(v.amount) || Number(v.amount) < 0)
      return void m.run(
        async () =>
          Promise.reject(new Error("Amount must be a number ≥ 0 with at most 2 decimals.")),
        () => {},
      );
    const ok = await m.run(
      () =>
        api.createEarning({
          platform_id: Number(v.platform_id),
          amount: v.amount,
          currency: v.currency,
          status: v.status,
          note: v.note || null,
        }),
      onDone,
    );
    if (ok) setV({ ...v, amount: "", note: "" });
  }

  return (
    <form
      onSubmit={submit}
      className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[1fr_8rem_6rem_9rem_1fr_auto]"
      noValidate
    >
      <Field label="Platform" htmlFor="e-platform">
        <Select
          id="e-platform"
          value={v.platform_id}
          onChange={(e) => setV({ ...v, platform_id: e.target.value })}
        >
          <option value="">Choose…</option>
          {platforms.state.kind === "ready" &&
            platforms.state.data.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
        </Select>
      </Field>
      <Field label="Amount" htmlFor="e-amount">
        <Input
          id="e-amount"
          inputMode="decimal"
          value={v.amount}
          onChange={(e) => setV({ ...v, amount: e.target.value })}
        />
      </Field>
      <Field label="Currency" htmlFor="e-currency">
        <Input
          id="e-currency"
          value={v.currency}
          onChange={(e) => setV({ ...v, currency: e.target.value })}
        />
      </Field>
      <Field label="Status" htmlFor="e-status">
        <Select
          id="e-status"
          value={v.status}
          onChange={(e) => setV({ ...v, status: e.target.value as EarningStatus })}
        >
          <option value="pending">Pending</option>
          <option value="confirmed">Confirmed</option>
        </Select>
      </Field>
      <Field label="Note" htmlFor="e-note">
        <Input id="e-note" value={v.note} onChange={(e) => setV({ ...v, note: e.target.value })} />
      </Field>
      <div className="flex items-end">
        <Button type="submit" disabled={m.busy}>
          Add reward
        </Button>
      </div>
      {m.error && (
        <p role="alert" className="text-sm text-red-400 sm:col-span-2 lg:col-span-6">
          {m.error}
        </p>
      )}
    </form>
  );
}

function AddTransaction({ onDone }: { onDone: () => void }) {
  const platforms = useApi((s) => api.platforms(s), []);
  const [v, setV] = useState({
    platform_id: "",
    type: "withdrawal" as TransactionType,
    amount: "",
    currency: "USD",
    method: "",
  });
  const m = useMutation();

  async function submit(e: FormEvent) {
    e.preventDefault();
    const fail = (msg: string) =>
      void m.run(
        async () => Promise.reject(new Error(msg)),
        () => {},
      );
    if (!v.platform_id) return fail("Choose a platform.");
    if (!AMOUNT_RE.test(v.amount) || Number(v.amount) === 0)
      return fail("Enter a non-zero amount with at most 2 decimals.");
    if (v.type !== "adjustment" && Number(v.amount) < 0)
      return fail("Only adjustments can be negative.");
    const ok = await m.run(
      () =>
        api.createTransaction({
          platform_id: Number(v.platform_id),
          type: v.type,
          amount: v.amount,
          currency: v.currency,
          method: v.method || null,
        }),
      onDone,
    );
    if (ok) setV({ ...v, amount: "", method: "" });
  }

  return (
    <form
      onSubmit={submit}
      className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[1fr_9rem_8rem_6rem_1fr_auto]"
      noValidate
    >
      <Field label="Platform" htmlFor="t-platform">
        <Select
          id="t-platform"
          value={v.platform_id}
          onChange={(e) => setV({ ...v, platform_id: e.target.value })}
        >
          <option value="">Choose…</option>
          {platforms.state.kind === "ready" &&
            platforms.state.data.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
        </Select>
      </Field>
      <Field label="Type" htmlFor="t-type">
        <Select
          id="t-type"
          value={v.type}
          onChange={(e) => setV({ ...v, type: e.target.value as TransactionType })}
        >
          <option value="withdrawal">Withdrawal</option>
          <option value="redemption">Redemption</option>
          <option value="adjustment">Adjustment</option>
        </Select>
      </Field>
      <Field label="Amount" htmlFor="t-amount">
        <Input
          id="t-amount"
          inputMode="decimal"
          value={v.amount}
          onChange={(e) => setV({ ...v, amount: e.target.value })}
        />
      </Field>
      <Field label="Currency" htmlFor="t-currency">
        <Input
          id="t-currency"
          value={v.currency}
          onChange={(e) => setV({ ...v, currency: e.target.value })}
        />
      </Field>
      <Field label="Method" htmlFor="t-method">
        <Input
          id="t-method"
          placeholder="e.g. PayPal"
          value={v.method}
          onChange={(e) => setV({ ...v, method: e.target.value })}
        />
      </Field>
      <div className="flex items-end">
        <Button type="submit" disabled={m.busy}>
          Add
        </Button>
      </div>
      {m.error && (
        <p role="alert" className="text-sm text-red-400 sm:col-span-2 lg:col-span-6">
          {m.error}
        </p>
      )}
    </form>
  );
}

export function EarningsPage() {
  const summary = useApi((s) => api.earningsSummary(s), []);
  const earnings = useApi((s) => api.earnings({}, s), []);
  const txs = useApi((s) => api.transactions(s), []);
  const m = useMutation();
  const reload = () => {
    summary.reload();
    earnings.reload();
    txs.reload();
  };

  return (
    <div className="flex flex-col gap-4">
      {summary.state.kind === "loading" && <LoadingState />}
      {summary.state.kind === "error" && (
        <ErrorState message={summary.state.message} onRetry={summary.reload} />
      )}
      {summary.state.kind === "ready" && (
        <>
          {summary.state.data.totals.length > 0 && (
            <section
              aria-label="Totals by currency"
              className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
            >
              {summary.state.data.totals.map((t) => (
                <TotalsCard key={t.currency} t={t} />
              ))}
            </section>
          )}
          <Card>
            <CardHeader>
              <CardTitle className="text-foreground">Rewards by month</CardTitle>
              <CardDescription>
                Confirmed by the month they were confirmed; pending by the month earned.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <EarningsChart monthly={summary.state.data.monthly} />
            </CardContent>
          </Card>
        </>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="text-foreground">Rewards</CardTitle>
          <CardDescription>
            Record a reward as pending until the platform shows it as credited, then confirm it.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <AddEarning onDone={reload} />
          {m.error && (
            <p role="alert" className="text-sm text-red-400">
              {m.error}
            </p>
          )}
          {earnings.state.kind === "loading" && <LoadingState />}
          {earnings.state.kind === "error" && (
            <ErrorState message={earnings.state.message} onRetry={earnings.reload} />
          )}
          {earnings.state.kind === "ready" &&
            (earnings.state.data.length === 0 ? (
              <EmptyState title="No rewards yet" />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-border text-muted-foreground border-b text-left text-xs">
                      <th className="py-2 pr-4 font-medium">Earned</th>
                      <th className="py-2 pr-4 font-medium">Platform</th>
                      <th className="py-2 pr-4 font-medium">Survey</th>
                      <th className="py-2 pr-4 text-right font-medium">Amount</th>
                      <th className="py-2 pr-4 font-medium">Status</th>
                      <th className="py-2 font-medium" />
                    </tr>
                  </thead>
                  <tbody className="divide-border divide-y">
                    {earnings.state.data.map((e) => (
                      <tr key={e.id}>
                        <td className="text-muted-foreground py-2 pr-4 whitespace-nowrap">
                          {formatDate(e.earned_at)}
                        </td>
                        <td className="py-2 pr-4">{e.platform.name}</td>
                        <td className="py-2 pr-4">
                          {e.survey_id ? (
                            <Link
                              className="text-primary hover:underline"
                              href={`/surveys/${e.survey_id}`}
                            >
                              #{e.survey_id}
                            </Link>
                          ) : (
                            <span className="text-muted-foreground">{e.note ?? "—"}</span>
                          )}
                        </td>
                        <td className="py-2 pr-4 text-right tabular-nums">
                          {formatMoney(e.amount, e.currency)}
                        </td>
                        <td className="py-2 pr-4">
                          <EarningBadge status={e.status} />
                        </td>
                        <td className="py-2 text-right whitespace-nowrap">
                          {e.status === "pending" && (
                            <Button
                              variant="ghost"
                              size="sm"
                              disabled={m.busy}
                              onClick={() => void m.run(() => api.confirmEarning(e.id), reload)}
                            >
                              <Check className="size-4" aria-hidden /> Confirm
                            </Button>
                          )}
                          {e.status !== "reversed" && (
                            <Button
                              variant="ghost"
                              size="sm"
                              disabled={m.busy}
                              onClick={() => void m.run(() => api.reverseEarning(e.id), reload)}
                            >
                              <Undo2 className="size-4" aria-hidden /> Reverse
                            </Button>
                          )}
                          <Button
                            variant="ghost"
                            size="sm"
                            aria-label="Delete reward"
                            disabled={m.busy}
                            onClick={() => void m.run(() => api.deleteEarning(e.id), reload)}
                          >
                            <Trash2 className="size-4" aria-hidden />
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-foreground">Redemptions and withdrawals</CardTitle>
          <CardDescription>
            Money or vouchers you took out. Only completed ones reduce the balance.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <AddTransaction onDone={reload} />
          {txs.state.kind === "loading" && <LoadingState />}
          {txs.state.kind === "error" && (
            <ErrorState message={txs.state.message} onRetry={txs.reload} />
          )}
          {txs.state.kind === "ready" &&
            (txs.state.data.length === 0 ? (
              <EmptyState title="Nothing withdrawn yet" />
            ) : (
              <ul className="divide-border divide-y text-sm">
                {txs.state.data.map((t) => (
                  <li key={t.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 py-2">
                    <span className="text-muted-foreground w-28">{formatDate(t.occurred_at)}</span>
                    <span className="flex-1">
                      {t.platform.name} · {t.type}
                      {t.method ? ` · ${t.method}` : ""}
                    </span>
                    <span className="tabular-nums">{formatMoney(t.amount, t.currency)}</span>
                    <TxBadge status={t.status} />
                    {t.status === "pending" && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() =>
                          void m.run(
                            () => api.updateTransaction(t.id, { status: "completed" }),
                            reload,
                          )
                        }
                      >
                        Mark completed
                      </Button>
                    )}
                    <Button
                      variant="ghost"
                      size="sm"
                      aria-label="Delete transaction"
                      onClick={() => void m.run(() => api.deleteTransaction(t.id), reload)}
                    >
                      <Trash2 className="size-4" aria-hidden />
                    </Button>
                  </li>
                ))}
              </ul>
            ))}
        </CardContent>
      </Card>
    </div>
  );
}
