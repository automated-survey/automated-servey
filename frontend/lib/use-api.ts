"use client";

import { type DependencyList, useEffect, useState } from "react";

export type ApiState<T> =
  { kind: "loading" } | { kind: "error"; message: string } | { kind: "ready"; data: T };

/**
 * Minimal data loader. `fetcher` gets an AbortSignal; the request re-runs when `deps`
 * change or when `reload()` is called.
 */
export function useApi<T>(
  fetcher: (signal: AbortSignal) => Promise<T>,
  deps: DependencyList,
): { state: ApiState<T>; reload: () => void } {
  const [state, setState] = useState<ApiState<T>>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const ctrl = new AbortController();
    fetcher(ctrl.signal).then(
      (data) => setState({ kind: "ready", data }),
      (err: unknown) => {
        if (ctrl.signal.aborted) return;
        setState({ kind: "error", message: err instanceof Error ? err.message : String(err) });
      },
    );
    return () => ctrl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, attempt]);

  return { state, reload: () => setAttempt((n) => n + 1) };
}
