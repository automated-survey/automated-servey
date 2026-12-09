"use client";

import { RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { type HealthResponse, fetchHealth } from "@/lib/api";

type State =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; data: HealthResponse };

const LABELS: Record<string, string> = { api: "Backend API", database: "Database" };

export function SystemStatus() {
  const [state, setState] = useState<State>({ kind: "loading" });

  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const ctrl = new AbortController();
    fetchHealth(ctrl.signal).then(
      (data) => setState({ kind: "ready", data }),
      (err: unknown) => {
        if (ctrl.signal.aborted) return;
        setState({
          kind: "error",
          message: err instanceof Error ? err.message : "Unknown error",
        });
      },
    );
    return () => ctrl.abort();
  }, [attempt]);

  const refresh = () => {
    setState({ kind: "loading" });
    setAttempt((n) => n + 1);
  };

  return (
    <Card>
      <CardHeader className="flex-row items-start justify-between">
        <div>
          <CardTitle className="text-foreground">System status</CardTitle>
          <CardDescription>Live check of the local backend and database.</CardDescription>
        </div>
        <Button
          variant="ghost"
          size="icon"
          aria-label="Refresh status"
          onClick={refresh}
          disabled={state.kind === "loading"}
        >
          <RefreshCw className={state.kind === "loading" ? "size-4 animate-spin" : "size-4"} />
        </Button>
      </CardHeader>
      <CardContent>
        {state.kind === "loading" && (
          <p className="text-muted-foreground text-sm" role="status">
            Checking…
          </p>
        )}
        {state.kind === "error" && (
          <div role="alert" className="text-sm">
            <Badge variant="danger">Backend unreachable</Badge>
            <p className="text-muted-foreground mt-2">
              Could not reach the API. Is the backend running on port 8000? ({state.message})
            </p>
          </div>
        )}
        {state.kind === "ready" && (
          <ul className="divide-border divide-y text-sm">
            {Object.entries(state.data.components).map(([name, c]) => (
              <li key={name} className="flex items-center justify-between py-2">
                <span>{LABELS[name] ?? name}</span>
                <Badge variant={c.status === "ok" ? "success" : "danger"}>
                  {c.status === "ok" ? "Healthy" : (c.detail ?? "Error")}
                </Badge>
              </li>
            ))}
            <li className="text-muted-foreground flex items-center justify-between py-2">
              <span>Version</span>
              <span className="tabular-nums">
                {state.data.version} · {state.data.environment}
              </span>
            </li>
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
