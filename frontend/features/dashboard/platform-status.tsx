"use client";

import { ErrorState, LoadingState } from "@/components/states";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ModeBadge } from "@/features/platforms/mode-badge";
import { api } from "@/lib/api";
import { useApi } from "@/lib/use-api";

export function PlatformStatus() {
  const { state, reload } = useApi((signal) => api.platforms(signal), []);
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-foreground">Platform connections</CardTitle>
        <CardDescription>No platform is connected automatically yet.</CardDescription>
      </CardHeader>
      <CardContent>
        {state.kind === "loading" && <LoadingState />}
        {state.kind === "error" && <ErrorState message={state.message} onRetry={reload} />}
        {state.kind === "ready" && (
          <ul className="divide-border divide-y text-sm">
            {state.data.map((p) => (
              <li key={p.id} className="flex items-center justify-between py-2">
                <span>{p.name}</span>
                <ModeBadge mode={p.integration_mode} />
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
