"use client";

import { ExternalLink } from "lucide-react";

import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Card, CardContent } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useApi } from "@/lib/use-api";

import { ModeBadge } from "./mode-badge";

export function PlatformList() {
  const { state, reload } = useApi((signal) => api.platforms(signal), []);

  if (state.kind === "loading") return <LoadingState />;
  if (state.kind === "error") return <ErrorState message={state.message} onRetry={reload} />;
  if (state.data.length === 0) return <EmptyState title="No platforms yet" />;

  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {state.data.map((p) => (
        <Card key={p.id}>
          <CardContent className="flex flex-col gap-3 pt-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-semibold">{p.name}</h2>
              <ModeBadge mode={p.integration_mode} />
            </div>
            {p.notes && <p className="text-muted-foreground text-sm">{p.notes}</p>}
            <div className="text-muted-foreground flex items-center justify-between text-xs">
              <span>{p.is_enabled ? "Enabled" : "Disabled"}</span>
              {p.website_url && (
                <a
                  href={p.website_url}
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
      ))}
    </div>
  );
}
