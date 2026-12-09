"use client";

import { Download, KeyRound, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { ErrorState, LoadingState } from "@/components/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, Input, Select } from "@/components/ui/form";
import {
  type AppSettings,
  DELETE_SCOPES,
  type DeleteScope,
  api,
  getApiToken,
  setApiToken,
} from "@/lib/api";
import { useApi } from "@/lib/use-api";

import { COUNT_LABELS, SCOPE_LABELS, describeCounts } from "./labels";

function errText(err: unknown): string {
  return err instanceof Error ? err.message : String(err);
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4 py-1.5 text-sm">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="text-right">{children}</dd>
    </div>
  );
}

function OnOff({
  on,
  onText = "On",
  offText = "Off",
}: {
  on: boolean;
  onText?: string;
  offText?: string;
}) {
  return <Badge variant={on ? "success" : "outline"}>{on ? onText : offText}</Badge>;
}

export function TokenCard({ onSaved }: { onSaved: () => void }) {
  const [value, setValue] = useState(() => getApiToken() ?? "");
  const [saved, setSaved] = useState<string | null>(null);
  const save = (token: string | null) => {
    setApiToken(token);
    setValue(token ?? "");
    setSaved(token ? "Token saved in this browser." : "Token removed from this browser.");
    onSaved();
  };
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <KeyRound className="size-4" aria-hidden /> Access token
        </CardTitle>
        <CardDescription>
          Only needed when the backend runs with API_TOKEN set. It stays in this browser and is sent
          with every request.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <Field label="Token" htmlFor="api-token">
          <Input
            id="api-token"
            type="password"
            autoComplete="off"
            value={value}
            onChange={(e) => setValue(e.target.value)}
          />
        </Field>
        <div className="flex gap-2">
          <Button size="sm" onClick={() => save(value.trim() || null)}>
            Save token
          </Button>
          <Button size="sm" variant="outline" onClick={() => save(null)}>
            Remove
          </Button>
        </div>
        {saved && (
          <p role="status" className="text-muted-foreground text-xs">
            {saved}
          </p>
        )}
      </CardContent>
    </Card>
  );
}

function OverviewCards({ s }: { s: AppSettings }) {
  return (
    <div className="grid gap-4 md:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle>App</CardTitle>
        </CardHeader>
        <CardContent>
          <dl>
            <Row label="Version">
              {s.app.name} {s.app.version}
            </Row>
            <Row label="Environment">{s.app.env}</Row>
            <Row label="Database version">{s.database_revision ?? "unknown"}</Row>
            <Row label="Access token">
              <OnOff on={s.security.api_token_set} onText="Required" offText="Not required" />
            </Row>
            <Row label="Secret key">
              {s.security.secret_key_is_default ? (
                <Badge variant="warning">Default, change it</Badge>
              ) : (
                <Badge variant="success">Set</Badge>
              )}
            </Row>
            <Row label="Allowed hosts">{s.security.allowed_hosts.join(", ")}</Row>
          </dl>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Features</CardTitle>
        </CardHeader>
        <CardContent>
          <dl>
            <Row label="AI assistant">
              <OnOff on={s.ai.configured} onText="Configured" offText="No API key" />
            </Row>
            <Row label="AI can read My Profile">
              <span className="flex items-center gap-2">
                <OnOff on={s.ai.profile_sharing} />
                <Link href="/profile" className="text-xs underline underline-offset-2">
                  Change
                </Link>
              </span>
            </Row>
            <Row label="Browser Assistant">
              <OnOff on={s.browser.enabled} />
              {s.browser.enabled && (
                <span className="text-muted-foreground ml-2 text-xs">
                  {s.browser.headless ? "headless" : "visible window"}
                </span>
              )}
            </Row>
            <Row label="Browser allowlist">
              {s.browser.allowed_hosts.length ? s.browser.allowed_hosts.join(", ") : "none"}
            </Row>
            <Row label="Scheduler">
              <OnOff on={s.scheduler.enabled} />
              {s.scheduler.enabled && (
                <span className="text-muted-foreground ml-2 text-xs">
                  every {s.scheduler.tick_seconds}s
                </span>
              )}
            </Row>
          </dl>
          <p className="text-muted-foreground mt-3 text-xs">
            These come from the backend .env file. Change them there and restart.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}

function DataCard({ retentionDays }: { retentionDays: number }) {
  const summary = useApi((signal) => api.privacySummary(signal), []);
  const [scope, setScope] = useState<DeleteScope>("ai_history");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  const run = async (fn: () => Promise<string>) => {
    setBusy(true);
    setMessage(null);
    try {
      setMessage({ ok: true, text: await fn() });
      summary.reload();
    } catch (err) {
      setMessage({ ok: false, text: errText(err) });
    } finally {
      setBusy(false);
    }
  };

  const doExport = () =>
    run(async () => {
      const blob = await api.exportData();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `survey-hub-export-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
      return "Export downloaded.";
    });

  const doDelete = () =>
    run(async () => {
      const counts = await api.deleteData(scope);
      setConfirm("");
      return describeCounts(counts);
    });

  return (
    <Card>
      <CardHeader>
        <CardTitle>Your data</CardTitle>
        <CardDescription>
          Everything is stored in your local database. Nothing leaves this machine unless you use
          the AI assistant with an API key.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-5">
        {summary.state.kind === "loading" && <LoadingState />}
        {summary.state.kind === "error" && (
          <ErrorState message={summary.state.message} onRetry={summary.reload} />
        )}
        {summary.state.kind === "ready" && (
          <dl className="grid gap-x-6 sm:grid-cols-2 lg:grid-cols-3" aria-label="Stored records">
            {Object.entries(summary.state.data).map(([key, n]) => (
              <Row key={key} label={COUNT_LABELS[key] ?? key}>
                {n}
              </Row>
            ))}
          </dl>
        )}

        <div className="flex flex-wrap items-center gap-3">
          <Button size="sm" variant="outline" onClick={doExport} disabled={busy}>
            <Download className="size-4" aria-hidden /> Export everything (JSON)
          </Button>
          <Button
            size="sm"
            variant="outline"
            disabled={busy}
            onClick={() => run(async () => describeCounts(await api.purgeExpired()))}
          >
            Clean up records older than {retentionDays} days
          </Button>
        </div>
        <p className="text-muted-foreground -mt-3 text-xs">
          Clean-up also runs once a day while the scheduler is on. It removes old logs, AI usage
          records, read notifications and finished browser runs. Surveys, earnings and profile facts
          are never removed by it.
        </p>

        <div className="border-border flex flex-col gap-3 rounded-lg border border-red-500/30 p-4">
          <h4 className="text-sm font-medium text-red-400">Delete data</h4>
          <Field label="What to delete" htmlFor="delete-scope" hint={SCOPE_LABELS[scope].detail}>
            <Select
              id="delete-scope"
              value={scope}
              onChange={(e) => setScope(e.target.value as DeleteScope)}
            >
              {DELETE_SCOPES.map((s) => (
                <option key={s} value={s}>
                  {SCOPE_LABELS[s].label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label='Type "DELETE" to confirm' htmlFor="delete-confirm">
            <Input
              id="delete-confirm"
              autoComplete="off"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
            />
          </Field>
          <div>
            <Button
              size="sm"
              variant="danger"
              disabled={busy || confirm !== "DELETE"}
              onClick={doDelete}
            >
              <Trash2 className="size-4" aria-hidden /> Delete {SCOPE_LABELS[scope].label}
            </Button>
          </div>
          <p className="text-muted-foreground text-xs">
            This cannot be undone. Make a backup first if you might want it back.
          </p>
        </div>

        {message && (
          <p
            role={message.ok ? "status" : "alert"}
            className={message.ok ? "text-sm text-emerald-400" : "text-sm text-red-400"}
          >
            {message.text}
          </p>
        )}
      </CardContent>
    </Card>
  );
}

function BackupCard() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Backup and restore</CardTitle>
        <CardDescription>
          Run these from the project folder. Backups go to ./backups.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <pre className="bg-muted overflow-x-auto rounded-md p-3 text-xs leading-relaxed">
          {[
            "python scripts/backup.py backup",
            "python scripts/backup.py verify backups/<file>.dump",
            "python scripts/backup.py restore backups/<file>.dump --yes",
          ].join("\n")}
        </pre>
        <p className="text-muted-foreground mt-2 text-xs">
          Restore replaces the current database. Stop the backend first. See the README for details.
        </p>
      </CardContent>
    </Card>
  );
}

export function SettingsPanel() {
  const settings = useApi((signal) => api.appSettings(signal), []);
  return (
    <div className="flex flex-col gap-4">
      <TokenCard onSaved={settings.reload} />
      {settings.state.kind === "loading" && <LoadingState />}
      {settings.state.kind === "error" && (
        <ErrorState message={settings.state.message} onRetry={settings.reload} />
      )}
      {settings.state.kind === "ready" && (
        <>
          <OverviewCards s={settings.state.data} />
          <DataCard retentionDays={settings.state.data.retention_days} />
        </>
      )}
      <BackupCard />
    </div>
  );
}
