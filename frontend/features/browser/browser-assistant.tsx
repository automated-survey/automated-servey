"use client";

import { Play, Save, ShieldCheck, Square, Trash2 } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { type FormEvent, useEffect, useState } from "react";

import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Badge, type BadgeVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, Input, Select } from "@/components/ui/form";
import {
  type BrowserApproval,
  type BrowserRun,
  type BrowserRunDetail,
  type RunStatus,
  api,
} from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { QuestionHelper } from "./question-helper";

export const RUN_STATUS: Record<RunStatus, { label: string; variant: BadgeVariant }> = {
  queued: { label: "Queued", variant: "outline" },
  running: { label: "Running", variant: "info" },
  waiting_for_user: { label: "Needs you", variant: "warning" },
  completed: { label: "Done", variant: "success" },
  blocked: { label: "Blocked", variant: "danger" },
  failed: { label: "Failed", variant: "danger" },
  cancelled: { label: "Cancelled", variant: "outline" },
};

const FINISHED: RunStatus[] = ["completed", "blocked", "failed", "cancelled"];
export const isFinished = (s: RunStatus) => FINISHED.includes(s);

const CAPTURED_LABELS: Record<string, string> = {
  title: "Title",
  external_id: "Survey ID",
  estimated_reward: "Reward",
  reward_currency: "Currency",
  estimated_duration_minutes: "Minutes",
  question_count: "Form fields",
};

/** Poll while something is still happening. */
function usePolling(active: boolean, reload: () => void, ms = 1500) {
  useEffect(() => {
    if (!active) return;
    const t = setInterval(reload, ms);
    return () => clearInterval(t);
  }, [active, reload, ms]);
}

function StartForm({ onStarted }: { onStarted: (run: BrowserRun) => void }) {
  const [url, setUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!url.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const run = await api.startBrowserRun(url.trim());
      setUrl("");
      onStarted(run);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-2" noValidate>
      <Field label="Page to open" htmlFor="run-url" hint="Must be on the allowlist.">
        <Input
          id="run-url"
          type="url"
          placeholder="http://127.0.0.1:8765/survey"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
        />
      </Field>
      <div>
        <Button type="submit" disabled={busy || !url.trim()}>
          <Play className="size-4" aria-hidden /> {busy ? "Starting…" : "Start run"}
        </Button>
      </div>
      {error && (
        <p role="alert" className="text-sm text-red-400">
          {error}
        </p>
      )}
    </form>
  );
}

export function ApprovalCard({
  approval,
  onDecided,
}: {
  approval: BrowserApproval;
  onDecided: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const items = approval.payload?.items ?? [];
  const isFill = approval.kind === "autofill";
  const [chosen, setChosen] = useState<Set<string>>(() => new Set(items.map((i) => i.selector)));
  const toggle = (sel: string) =>
    setChosen((prev) => {
      const next = new Set(prev);
      if (next.has(sel)) next.delete(sel);
      else next.add(sel);
      return next;
    });

  async function decide(approve: boolean) {
    setBusy(true);
    setError(null);
    try {
      const selectors = isFill
        ? items.map((i) => i.selector).filter((s) => chosen.has(s))
        : undefined;
      await api.decideApproval(approval.id, approve, selectors);
      onDecided();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      role="region"
      aria-label="Waiting for your decision"
      className="rounded-md border border-amber-500/40 bg-amber-500/5 p-4"
    >
      <p className="text-sm font-medium">{approval.summary}</p>
      {isFill && items.length > 0 && (
        <table className="mt-3 w-full text-sm">
          <thead className="text-muted-foreground text-left text-xs">
            <tr>
              <th className="w-8 py-1 font-normal">
                <span className="sr-only">Fill</span>
              </th>
              <th className="py-1 font-normal">Field on the page</th>
              <th className="py-1 font-normal">Value</th>
              <th className="py-1 font-normal">From your fact</th>
            </tr>
          </thead>
          <tbody>
            {items.map((i) => (
              <tr key={i.selector} className="border-border border-t">
                <td className="py-1.5 pr-2">
                  <input
                    type="checkbox"
                    aria-label={`Fill ${i.field_label}`}
                    checked={chosen.has(i.selector)}
                    onChange={() => toggle(i.selector)}
                  />
                </td>
                <td className="py-1.5 pr-2">
                  {i.field_label}
                  {i.match === "similar" && (
                    <Badge variant="warning" className="ml-2">
                      similar wording, check it
                    </Badge>
                  )}
                </td>
                <td className="py-1.5 pr-2 font-medium">{i.value}</td>
                <td className="text-muted-foreground py-1.5">{i.fact_label}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p className="text-muted-foreground mt-2 text-xs">
        Expires {formatDate(approval.expires_at, true)}.
        {isFill && " Only the ticked fields are filled. Nothing is submitted."}
      </p>
      <div className="mt-3 flex gap-2">
        <Button
          size="sm"
          disabled={busy || (isFill && chosen.size === 0)}
          onClick={() => void decide(true)}
        >
          {isFill
            ? `Fill ${chosen.size} field${chosen.size === 1 ? "" : "s"}`
            : approval.payload?.handover
              ? "Done"
              : "Continue"}
        </Button>
        <Button size="sm" variant="outline" disabled={busy} onClick={() => void decide(false)}>
          {isFill ? "Don't fill" : "Stop"}
        </Button>
      </div>
      {error && (
        <p role="alert" className="mt-2 text-sm text-red-400">
          {error}
        </p>
      )}
    </div>
  );
}

function SaveAsSurvey({ run, onSaved }: { run: BrowserRunDetail; onSaved: () => void }) {
  const platforms = useApi((s) => api.platforms(s), []);
  const [platformId, setPlatformId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (run.survey_id) {
    return (
      <p className="text-sm">
        Saved as{" "}
        <Link href={`/surveys/${run.survey_id}`} className="text-primary hover:underline">
          survey #{run.survey_id}
        </Link>
        .
      </p>
    );
  }
  if (platforms.state.kind !== "ready") return null;
  const assisted = platforms.state.data.filter((p) => p.integration_mode === "user_assisted");

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await api.importBrowserRun(run.id, Number(platformId));
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  if (assisted.length === 0) {
    return (
      <p className="text-muted-foreground text-sm">
        To save this as a survey, set its platform to User-assisted on{" "}
        <Link href="/platforms" className="text-primary hover:underline">
          Platforms
        </Link>
        .
      </p>
    );
  }
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Select
        aria-label="Platform for this survey"
        className="w-auto"
        value={platformId}
        onChange={(e) => setPlatformId(e.target.value)}
      >
        <option value="">Platform…</option>
        {assisted.map((p) => (
          <option key={p.id} value={p.id}>
            {p.name}
          </option>
        ))}
      </Select>
      <Button
        size="sm"
        variant="outline"
        disabled={!platformId || busy}
        onClick={() => void save()}
      >
        <Save className="size-4" aria-hidden /> Save as survey
      </Button>
      {error && (
        <span role="alert" className="text-sm text-red-400">
          {error}
        </span>
      )}
    </div>
  );
}

function RunDetail({ id, onChanged }: { id: number; onChanged: () => void }) {
  const { state, reload } = useApi((s) => api.browserRun(id, s), [id]);
  const running = state.kind === "ready" && !isFinished(state.data.status);
  usePolling(running, reload);

  if (state.kind === "loading") return <LoadingState />;
  if (state.kind === "error") return <ErrorState message={state.message} onRetry={reload} />;
  const r: BrowserRunDetail = state.data;
  const pending = r.approvals.filter((a) => a.status === "pending");
  const refresh = () => {
    reload();
    onChanged();
  };

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant={RUN_STATUS[r.status].variant}>{RUN_STATUS[r.status].label}</Badge>
        {r.page_kind && <Badge variant="outline">page: {r.page_kind}</Badge>}
        <span className="text-muted-foreground truncate text-sm">
          {r.current_url ?? r.start_url}
        </span>
        <span className="ml-auto flex gap-2">
          {!isFinished(r.status) ? (
            <Button
              size="sm"
              variant="outline"
              disabled={r.cancel_requested}
              onClick={() => void api.cancelBrowserRun(r.id).then(refresh)}
            >
              <Square className="size-4" aria-hidden />
              {r.cancel_requested ? "Stopping…" : "Stop run"}
            </Button>
          ) : (
            <Button
              size="sm"
              variant="ghost"
              aria-label="Delete run"
              onClick={() => void api.deleteBrowserRun(r.id).then(onChanged)}
            >
              <Trash2 className="size-4" aria-hidden />
            </Button>
          )}
        </span>
      </div>
      {r.step && <p className="text-sm">{r.step}</p>}
      {r.error && <p className="text-sm text-red-400">{r.error}</p>}

      {pending.map((a) => (
        <ApprovalCard key={a.id} approval={a} onDecided={refresh} />
      ))}

      {r.captured && Object.keys(r.captured).length > 0 && (
        <div>
          <h3 className="mb-2 text-sm font-medium">What the page says about itself</h3>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm sm:grid-cols-3">
            {Object.entries(r.captured)
              .filter(([, v]) => typeof v === "string" || typeof v === "number")
              .map(([k, v]) => (
                <div key={k}>
                  <dt className="text-muted-foreground text-xs">{CAPTURED_LABELS[k] ?? k}</dt>
                  <dd>{String(v)}</dd>
                </div>
              ))}
          </dl>
          {r.captured.title && (
            <div className="mt-3">
              <SaveAsSurvey run={r} onSaved={refresh} />
            </div>
          )}
        </div>
      )}

      {(r.captured?.questions?.length ?? 0) > 0 && <QuestionHelper run={r} onChanged={reload} />}

      <div>
        <h3 className="mb-2 text-sm font-medium">Activity</h3>
        {r.logs.length === 0 ? (
          <p className="text-muted-foreground text-sm">Nothing yet.</p>
        ) : (
          <ol className="flex flex-col gap-1.5 text-sm">
            {r.logs.map((l) => (
              <li key={l.id} className="flex gap-3">
                <span className="text-muted-foreground w-20 shrink-0 text-xs tabular-nums">
                  {new Date(l.created_at).toLocaleTimeString()}
                </span>
                <span
                  className={cn(
                    l.level === "error" && "text-red-400",
                    l.level === "warning" && "text-amber-400",
                  )}
                >
                  {l.message}
                </span>
              </li>
            ))}
          </ol>
        )}
      </div>
    </div>
  );
}

export function BrowserAssistant() {
  const router = useRouter();
  const params = useSearchParams();
  const selected = Number(params.get("run")) || null;
  const status = useApi((s) => api.browserStatus(s), []);
  const runs = useApi((s) => api.browserRuns(s), []);
  const anyActive =
    runs.state.kind === "ready" && runs.state.data.some((r) => !isFinished(r.status));
  usePolling(anyActive, runs.reload, 3000);

  const select = (id: number | null) => router.replace(id ? `/browser?run=${id}` : "/browser");

  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <div className="flex flex-col gap-4">
        <Card>
          <CardHeader>
            <CardTitle className="text-foreground flex items-center gap-2">
              <ShieldCheck className="size-4" aria-hidden /> How it works
            </CardTitle>
            <CardDescription>
              It opens one allowlisted page, reads it and stops. It never submits, never clicks on
              the page and never solves CAPTCHAs. It fills fields only from My Profile and only
              after you approve the exact list.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            {status.state.kind === "ready" && (
              <div className="text-sm">
                <p>
                  Allowed hosts:{" "}
                  {status.state.data.allowed_hosts.map((h) => (
                    <code key={h} className="bg-accent mr-1 rounded px-1 text-xs">
                      {h}
                    </code>
                  ))}
                </p>
                <p className="text-muted-foreground mt-1 text-xs">
                  {status.state.data.headless
                    ? "Headless: no visible window, so steps that need you can only be stopped."
                    : "A browser window opens on this computer for steps that need you."}{" "}
                  Change hosts with BROWSER_ALLOWED_HOSTS.
                </p>
                {!status.state.data.enabled && (
                  <p role="alert" className="mt-2 text-amber-400">
                    The browser assistant is turned off (BROWSER_ENABLED=false).
                  </p>
                )}
              </div>
            )}
            <StartForm
              onStarted={(run) => {
                runs.reload();
                select(run.id);
              }}
            />
            <p className="text-muted-foreground text-xs">
              Try it with the local test site: <code>python -m testsite.server</code> in{" "}
              <code>backend/</code>, then open <code>http://127.0.0.1:8765/survey</code>.
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Runs</CardTitle>
          </CardHeader>
          <CardContent>
            {runs.state.kind === "loading" && <LoadingState />}
            {runs.state.kind === "error" && (
              <ErrorState message={runs.state.message} onRetry={runs.reload} />
            )}
            {runs.state.kind === "ready" && runs.state.data.length === 0 && (
              <EmptyState title="No runs yet" />
            )}
            {runs.state.kind === "ready" && runs.state.data.length > 0 && (
              <ul className="flex flex-col gap-1">
                {runs.state.data.map((r) => (
                  <li key={r.id}>
                    <button
                      type="button"
                      onClick={() => select(r.id)}
                      aria-current={selected === r.id ? "true" : undefined}
                      className={cn(
                        "hover:bg-accent/60 flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm",
                        selected === r.id && "bg-accent",
                      )}
                    >
                      <Badge variant={RUN_STATUS[r.status].variant}>
                        {RUN_STATUS[r.status].label}
                      </Badge>
                      <span className="truncate">{r.start_url}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>

      <Card className="lg:col-span-2">
        <CardHeader>
          <CardTitle className="text-foreground flex items-center gap-2">
            Run details
            {selected && (
              <span className="text-muted-foreground text-sm font-normal">#{selected}</span>
            )}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {selected ? (
            <RunDetail
              key={selected}
              id={selected}
              onChanged={() => {
                runs.reload();
                status.reload();
              }}
            />
          ) : (
            <EmptyState
              title="Pick a run"
              description="Start a run or choose one from the list to see what it found."
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
