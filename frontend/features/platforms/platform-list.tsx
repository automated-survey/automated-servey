"use client";

import { ExternalLink, RefreshCw, Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Select } from "@/components/ui/form";
import { type Capability, type IntegrationMode, type Platform, api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/use-api";

import { ModeBadge } from "./mode-badge";

export const CAPABILITY_LABELS: Record<Capability, string> = {
  manual_entry: "Manual entry",
  browser_assist: "Browser assistant",
  validate_connection: "Connection check",
  discover_surveys: "Survey discovery",
  survey_details: "Survey details",
};

function PlatformCard({ platform, onChanged }: { platform: Platform; onChanged: () => void }) {
  const info = useApi((s) => api.integration(platform.id, s), [platform.id]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const run = async (fn: () => Promise<string | null>) => {
    setBusy(true);
    setMessage(null);
    try {
      setMessage(await fn());
      info.reload();
      onChanged();
    } catch (err) {
      setMessage(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  const i = info.state.kind === "ready" ? info.state.data : null;
  const canDiscover = i?.capabilities.includes("discover_surveys") ?? false;

  return (
    <Card>
      <CardContent className="flex flex-col gap-3 pt-5">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-semibold">{platform.name}</h2>
          <ModeBadge mode={platform.integration_mode} />
        </div>
        {info.state.kind === "loading" && <LoadingState />}
        {info.state.kind === "error" && (
          <ErrorState message={info.state.message} onRetry={info.reload} />
        )}
        {i && (
          <>
            <div className="flex flex-wrap gap-1">
              {i.capabilities.map((c) => (
                <Badge key={c} variant="outline">
                  {CAPABILITY_LABELS[c]}
                </Badge>
              ))}
            </div>
            <dl className="flex flex-col gap-2 text-sm">
              <div>
                <dt className="text-muted-foreground text-xs">Official API</dt>
                <dd>{i.report.official_api}</dd>
              </div>
              <div>
                <dt className="text-muted-foreground text-xs">Automation</dt>
                <dd>{i.report.automation_terms}</dd>
              </div>
              {i.connection_detail && (
                <div>
                  <dt className="text-muted-foreground text-xs">
                    Last check {formatDate(i.connection_checked_at, true)}
                  </dt>
                  <dd>{i.connection_detail}</dd>
                </div>
              )}
            </dl>
            {i.report.checked_on && (
              <p className="text-muted-foreground text-xs">
                Researched {i.report.checked_on}.{" "}
                {i.report.sources.map((s, n) => (
                  <a
                    key={s}
                    href={s}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="hover:text-foreground mr-1 underline"
                  >
                    source {n + 1}
                  </a>
                ))}
              </p>
            )}
          </>
        )}
        <div className="flex flex-wrap items-center gap-2">
          <Select
            aria-label={`Mode for ${platform.name}`}
            className="w-auto"
            value={platform.integration_mode}
            disabled={busy}
            onChange={(e) => {
              const mode = e.target.value as IntegrationMode;
              void run(async () => {
                await api.updatePlatform(platform.id, { integration_mode: mode });
                return null;
              });
            }}
          >
            <option value="manual">Manual entry</option>
            <option value="user_assisted">User-assisted</option>
            {i?.verified_integration && <option value="official_api">Official API</option>}
          </Select>
          <Button
            size="sm"
            variant="outline"
            disabled={busy}
            onClick={() =>
              void run(async () => {
                await api.validatePlatform(platform.id);
                return null;
              })
            }
          >
            <RefreshCw className="size-4" aria-hidden /> Check
          </Button>
          {canDiscover && (
            <Button
              size="sm"
              variant="outline"
              disabled={busy}
              onClick={() =>
                void run(async () => {
                  const r = await api.discoverSurveys(platform.id);
                  return `Found ${r.found}: ${r.created.length} added, ${r.duplicates} already known, ${r.unavailable} unavailable.`;
                })
              }
            >
              <Search className="size-4" aria-hidden /> Find surveys
            </Button>
          )}
        </div>
        {message && (
          <p role="status" className="text-sm">
            {message}
          </p>
        )}
        <div className="text-muted-foreground flex items-center justify-between text-xs">
          <span>{platform.is_enabled ? "Enabled" : "Disabled"}</span>
          {platform.integration_mode === "user_assisted" && (
            <Link href="/browser" className="hover:text-foreground">
              Open browser assistant
            </Link>
          )}
          {platform.website_url && (
            <a
              href={platform.website_url}
              target="_blank"
              rel="noopener noreferrer"
              className="hover:text-foreground inline-flex items-center gap-1"
            >
              Website <ExternalLink className="size-3" aria-hidden />
            </a>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

export function PlatformList() {
  const { state, reload } = useApi((signal) => api.platforms(signal), []);

  if (state.kind === "loading") return <LoadingState />;
  if (state.kind === "error") return <ErrorState message={state.message} onRetry={reload} />;
  if (state.data.length === 0) return <EmptyState title="No platforms yet" />;

  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {state.data.map((p) => (
        <PlatformCard key={p.id} platform={p} onChanged={reload} />
      ))}
    </div>
  );
}
