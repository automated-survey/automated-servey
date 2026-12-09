"use client";

import { ArrowLeft, ExternalLink, Pencil, Trash2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { PageHeader } from "@/components/page-header";
import { ErrorState, LoadingState } from "@/components/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/form";
import { type Survey, type SurveyStatus, api } from "@/lib/api";
import { MISSING, STATUS_LABELS, formatDate, formatDuration, formatMoney } from "@/lib/format";
import { useApi } from "@/lib/use-api";

import { RewardPanel } from "./reward-panel";
import { StatusBadge } from "./status-badge";

function Detail({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-muted-foreground text-xs">{label}</dt>
      <dd className="mt-0.5 text-sm">{children}</dd>
    </div>
  );
}

function StatusActions({ survey, onChanged }: { survey: Survey; onChanged: () => void }) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState<SurveyStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (survey.allowed_next_statuses.length === 0) {
    return <p className="text-muted-foreground text-sm">This status is final.</p>;
  }

  async function change(to: SurveyStatus) {
    setBusy(to);
    setError(null);
    try {
      await api.changeStatus(survey.id, to, note.trim());
      setNote("");
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <Textarea
        aria-label="Note for this change (optional)"
        placeholder="Note (optional), e.g. screened out after question 3"
        className="min-h-16"
        value={note}
        onChange={(e) => setNote(e.target.value)}
      />
      <div className="flex flex-wrap gap-2">
        {survey.allowed_next_statuses.map((s) => (
          <Button
            key={s}
            variant="outline"
            size="sm"
            disabled={busy !== null}
            onClick={() => void change(s)}
          >
            {busy === s ? "Saving…" : `Mark ${STATUS_LABELS[s].toLowerCase()}`}
          </Button>
        ))}
      </div>
      {error && (
        <p role="alert" className="text-sm text-red-400">
          {error}
        </p>
      )}
    </div>
  );
}

function DeleteButton({ id }: { id: number }) {
  const router = useRouter();
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!confirming) {
    return (
      <Button variant="ghost" size="sm" onClick={() => setConfirming(true)}>
        <Trash2 className="size-4" aria-hidden /> Delete
      </Button>
    );
  }
  return (
    <div className="flex items-center gap-2">
      <span className="text-muted-foreground text-sm">Delete with its history?</span>
      <Button
        variant="danger"
        size="sm"
        onClick={async () => {
          try {
            await api.deleteSurvey(id);
            router.push("/surveys");
          } catch (err) {
            setError(err instanceof Error ? err.message : String(err));
          }
        }}
      >
        Delete
      </Button>
      <Button variant="ghost" size="sm" onClick={() => setConfirming(false)}>
        Keep
      </Button>
      {error && <span className="text-sm text-red-400">{error}</span>}
    </div>
  );
}

export function SurveyDetail({ id }: { id: number }) {
  const survey = useApi((signal) => api.survey(id, signal), [id]);
  const events = useApi((signal) => api.events(id, signal), [id]);
  const reloadAll = () => {
    survey.reload();
    events.reload();
  };

  if (survey.state.kind === "loading") return <LoadingState />;
  if (survey.state.kind === "error") {
    return <ErrorState message={survey.state.message} onRetry={survey.reload} />;
  }
  const s = survey.state.data;

  return (
    <>
      <Link
        href="/surveys"
        className="text-muted-foreground hover:text-foreground mb-4 inline-flex items-center gap-1 text-sm"
      >
        <ArrowLeft className="size-4" aria-hidden /> All surveys
      </Link>
      <PageHeader
        title={s.title}
        description={`${s.platform.name}${s.external_id ? ` · ID ${s.external_id}` : ""}`}
        actions={
          <div className="flex items-center gap-2">
            <StatusBadge status={s.status} />
            <Link
              href={`/surveys/${s.id}/edit`}
              className={buttonVariants({ variant: "ghost", size: "sm" })}
            >
              <Pencil className="size-4" aria-hidden /> Edit
            </Link>
            <DeleteButton id={s.id} />
          </div>
        }
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-foreground">Details</CardTitle>
          </CardHeader>
          <CardContent>
            <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3">
              <Detail label="Estimated reward">
                {formatMoney(s.estimated_reward, s.reward_currency)}
              </Detail>
              <Detail label="Duration">{formatDuration(s.estimated_duration_minutes)}</Detail>
              <Detail label="Time you spent">{formatDuration(s.time_spent_minutes)}</Detail>
              <Detail label="Expires">{formatDate(s.expires_at, true)}</Detail>
              <Detail label="Discovered">{formatDate(s.discovered_at, true)}</Detail>
              <Detail label="Source">{s.source}</Detail>
              <Detail label="Last checked">{formatDate(s.last_checked_at, true)}</Detail>
              <Detail label="Link">
                {s.survey_url ? (
                  <a
                    href={s.survey_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-primary inline-flex items-center gap-1 hover:underline"
                  >
                    Open survey <ExternalLink className="size-3" aria-hidden />
                  </a>
                ) : (
                  MISSING
                )}
              </Detail>
            </dl>
            {s.description && (
              <p className="text-muted-foreground mt-4 text-sm whitespace-pre-wrap">
                {s.description}
              </p>
            )}
            <p className="text-muted-foreground mt-4 text-xs">
              Rewards here are estimates from the platform. They become income only when you record
              them as confirmed.
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Update status</CardTitle>
            <CardDescription>You decide when a survey moves on.</CardDescription>
          </CardHeader>
          <CardContent>
            <StatusActions survey={s} onChanged={reloadAll} />
          </CardContent>
        </Card>

        <div className="lg:col-span-3">
          <RewardPanel survey={s} onChanged={reloadAll} />
        </div>

        <Card className="lg:col-span-3">
          <CardHeader>
            <CardTitle className="text-foreground">History</CardTitle>
          </CardHeader>
          <CardContent>
            {events.state.kind === "loading" && <LoadingState />}
            {events.state.kind === "error" && (
              <ErrorState message={events.state.message} onRetry={events.reload} />
            )}
            {events.state.kind === "ready" && (
              <ol className="flex flex-col gap-3">
                {[...events.state.data].reverse().map((e) => (
                  <li key={e.id} className="flex flex-wrap items-start gap-x-3 gap-y-1 text-sm">
                    <span className="text-muted-foreground w-40 shrink-0 tabular-nums">
                      {formatDate(e.created_at, true)}
                    </span>
                    <span className="flex items-center gap-1.5">
                      {e.from_status && (
                        <>
                          <StatusBadge status={e.from_status} />
                          <span aria-hidden>→</span>
                        </>
                      )}
                      <StatusBadge status={e.to_status} />
                    </span>
                    {e.note && <span className="text-muted-foreground">{e.note}</span>}
                  </li>
                ))}
              </ol>
            )}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
