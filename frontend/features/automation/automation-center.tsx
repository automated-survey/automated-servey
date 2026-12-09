"use client";

import { Pause, Play, RotateCw, Square } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/form";
import { type AutomationJob, api } from "@/lib/api";
import { MISSING, formatDate } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { RUN_STATUS_LABELS, WORKFLOW_LABELS, formatInterval } from "./labels";

const INTERVALS = [15, 30, 60, 180, 360, 720, 1440];

function usePolling(active: boolean, reload: () => void, ms = 2000) {
  useEffect(() => {
    if (!active) return;
    const t = setInterval(reload, ms);
    return () => clearInterval(t);
  }, [active, reload, ms]);
}

function JobRow({
  job,
  onChanged,
  onError,
}: {
  job: AutomationJob;
  onChanged: () => void;
  onError: (m: string) => void;
}) {
  const [busy, setBusy] = useState(false);
  const act = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    try {
      await fn();
      onChanged();
    } catch (err) {
      onError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };
  const last = job.last_status ? RUN_STATUS_LABELS[job.last_status] : null;
  const label = `${WORKFLOW_LABELS[job.workflow_type]} for ${job.platform_name}`;

  return (
    <tr className="border-border border-t align-top">
      <td className="py-2 pr-3">
        <div>{WORKFLOW_LABELS[job.workflow_type]}</div>
        <div className={cn("text-xs", job.supported ? "text-muted-foreground" : "text-amber-400")}>
          {job.support_note}
        </div>
      </td>
      <td className="py-2 pr-3">{job.platform_name}</td>
      <td className="py-2 pr-3">
        {job.running_run_id ? (
          <Badge variant="info">Running</Badge>
        ) : (
          <Badge variant={job.state === "active" ? "success" : "outline"}>
            {job.state === "active" ? "Active" : "Paused"}
          </Badge>
        )}
      </td>
      <td className="py-2 pr-3 whitespace-nowrap">
        {job.last_run_at ? formatDate(job.last_run_at, true) : MISSING}
        {last && (
          <Badge variant={last.variant} className="ml-2">
            {last.label}
          </Badge>
        )}
      </td>
      <td className="py-2 pr-3 whitespace-nowrap">
        {job.next_run_at ? formatDate(job.next_run_at, true) : MISSING}
      </td>
      <td className="py-2 pr-3">
        <Select
          aria-label={`Interval for ${label}`}
          className="h-8 w-auto text-xs"
          value={job.interval_minutes}
          disabled={busy}
          onChange={(e) =>
            void act(() => api.updateJob(job.id, { interval_minutes: Number(e.target.value) }))
          }
        >
          {[...new Set([...INTERVALS, job.interval_minutes])]
            .sort((a, b) => a - b)
            .map((m) => (
              <option key={m} value={m}>
                {formatInterval(m)}
              </option>
            ))}
        </Select>
      </td>
      <td className="py-2 text-right whitespace-nowrap">
        <Button
          size="sm"
          variant="ghost"
          aria-label={`Run ${label} now`}
          disabled={busy || job.running_run_id !== null}
          onClick={() => void act(() => api.jobAction(job.id, "run"))}
        >
          <RotateCw className="size-4" aria-hidden />
        </Button>
        {job.state === "active" ? (
          <Button
            size="sm"
            variant="ghost"
            aria-label={`Pause ${label}`}
            disabled={busy}
            onClick={() => void act(() => api.jobAction(job.id, "pause"))}
          >
            <Pause className="size-4" aria-hidden />
          </Button>
        ) : (
          <Button
            size="sm"
            variant="ghost"
            aria-label={`Resume ${label}`}
            disabled={busy}
            onClick={() => void act(() => api.jobAction(job.id, "resume"))}
          >
            <Play className="size-4" aria-hidden />
          </Button>
        )}
        {job.running_run_id && (
          <Button
            size="sm"
            variant="ghost"
            aria-label={`Stop ${label}`}
            disabled={busy}
            onClick={() => void act(() => api.stopRun(job.running_run_id as number))}
          >
            <Square className="size-4" aria-hidden />
          </Button>
        )}
      </td>
    </tr>
  );
}

function RunLog({ id }: { id: number }) {
  const { state, reload } = useApi((s) => api.automationRun(id, s), [id]);
  usePolling(state.kind === "ready" && state.data.status === "running", reload);
  if (state.kind === "loading") return <LoadingState />;
  if (state.kind === "error") return <ErrorState message={state.message} onRetry={reload} />;
  const r = state.data;
  return (
    <div className="flex flex-col gap-2 text-sm">
      <p>
        {WORKFLOW_LABELS[r.workflow_type]} · {r.platform_name} · {r.trigger} · attempt {r.attempts}
      </p>
      {r.summary && <p>{r.summary}</p>}
      {r.error && <p className="text-red-400">{r.error}</p>}
      <ol className="flex flex-col gap-1">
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
    </div>
  );
}

export function AutomationCenter() {
  const router = useRouter();
  const params = useSearchParams();
  const selected = Number(params.get("run")) || null;
  const status = useApi((s) => api.schedulerStatus(s), []);
  const jobs = useApi((s) => api.automationJobs(s), []);
  const runs = useApi((s) => api.automationRuns({ limit: 30 }, s), []);
  const [error, setError] = useState<string | null>(null);
  const busy =
    (jobs.state.kind === "ready" && jobs.state.data.some((j) => j.running_run_id)) ||
    (runs.state.kind === "ready" && runs.state.data.some((r) => r.status === "running"));
  const reloadAll = () => {
    setError(null);
    jobs.reload();
    runs.reload();
    status.reload();
  };
  const anyActive =
    jobs.state.kind === "ready" && jobs.state.data.some((j) => j.state === "active");
  // Fast while something runs; slower while active workflows may start on their own.
  usePolling(busy || anyActive, reloadAll, busy ? 2000 : 5000);

  return (
    <div className="flex flex-col gap-4">
      {status.state.kind === "ready" && (
        <Card>
          <CardContent className="flex flex-wrap items-center gap-3 pt-5 text-sm">
            <Badge variant={status.state.data.running ? "success" : "outline"}>
              Scheduler {status.state.data.running ? "on" : "off"}
            </Badge>
            <span className="text-muted-foreground">
              {status.state.data.running
                ? `Checks for due workflows every ${status.state.data.tick_seconds} s. ${status.state.data.active_jobs} active.`
                : "Set SCHEDULER_ENABLED=true to run active workflows on their schedule. Run now works either way."}
            </span>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="text-foreground">Workflows</CardTitle>
          <CardDescription>
            Workflows only use what each platform&apos;s adapter supports. Without a verified
            integration they skip and say so. They never answer or submit surveys.
          </CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          {error && (
            <p role="alert" className="mb-3 text-sm text-red-400">
              {error}
            </p>
          )}
          {jobs.state.kind === "loading" && <LoadingState />}
          {jobs.state.kind === "error" && (
            <ErrorState message={jobs.state.message} onRetry={jobs.reload} />
          )}
          {jobs.state.kind === "ready" && (
            <table className="w-full text-sm">
              <thead className="text-muted-foreground text-left text-xs">
                <tr>
                  <th className="py-2 font-normal">Workflow</th>
                  <th className="py-2 font-normal">Platform</th>
                  <th className="py-2 font-normal">Status</th>
                  <th className="py-2 font-normal">Last run</th>
                  <th className="py-2 font-normal">Next run</th>
                  <th className="py-2 font-normal">Schedule</th>
                  <th className="py-2 font-normal">
                    <span className="sr-only">Controls</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {jobs.state.data.map((j) => (
                  <JobRow key={j.id} job={j} onChanged={reloadAll} onError={setError} />
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Execution history</CardTitle>
          </CardHeader>
          <CardContent>
            {runs.state.kind === "loading" && <LoadingState />}
            {runs.state.kind === "error" && (
              <ErrorState message={runs.state.message} onRetry={runs.reload} />
            )}
            {runs.state.kind === "ready" && runs.state.data.length === 0 && (
              <EmptyState title="No runs yet" description="Press Run now on a workflow." />
            )}
            {runs.state.kind === "ready" && runs.state.data.length > 0 && (
              <ul className="flex flex-col gap-1">
                {runs.state.data.map((r) => (
                  <li key={r.id}>
                    <button
                      type="button"
                      onClick={() => router.replace(`/automation?run=${r.id}`)}
                      aria-current={selected === r.id ? "true" : undefined}
                      className={cn(
                        "hover:bg-accent/60 flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm",
                        selected === r.id && "bg-accent",
                      )}
                    >
                      <Badge variant={RUN_STATUS_LABELS[r.status].variant}>
                        {RUN_STATUS_LABELS[r.status].label}
                      </Badge>
                      <span className="truncate">
                        {WORKFLOW_LABELS[r.workflow_type]} · {r.platform_name}
                      </span>
                      <span className="text-muted-foreground ml-auto shrink-0 text-xs">
                        {formatDate(r.started_at, true)}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Execution log</CardTitle>
          </CardHeader>
          <CardContent>
            {selected ? (
              <RunLog key={selected} id={selected} />
            ) : (
              <EmptyState title="Pick a run to see its log" />
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
