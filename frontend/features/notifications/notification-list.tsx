"use client";

import Link from "next/link";

import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

export function NotificationList({
  limit = 20,
  compact = false,
}: {
  limit?: number;
  compact?: boolean;
}) {
  const { state, reload } = useApi((s) => api.notifications({ limit }, s), [limit]);

  if (state.kind === "loading") return <LoadingState />;
  if (state.kind === "error") return <ErrorState message={state.message} onRetry={reload} />;
  if (state.data.length === 0) {
    return <EmptyState title="Nothing needs your attention" />;
  }
  const unread = state.data.filter((n) => !n.read_at).length;

  return (
    <div className="flex flex-col gap-2">
      {unread > 0 && (
        <div className="flex justify-end">
          <Button
            variant="ghost"
            size="sm"
            onClick={async () => {
              await api.markAllRead();
              reload();
            }}
          >
            Mark all read ({unread})
          </Button>
        </div>
      )}
      <ul className="flex flex-col gap-3 text-sm">
        {state.data.map((n) => {
          const content = (
            <>
              <span className={cn("flex items-center gap-2", n.read_at ? "" : "font-medium")}>
                {!n.read_at && (
                  <span className="bg-primary size-2 shrink-0 rounded-full" aria-label="Unread" />
                )}
                {n.title}
              </span>
              {n.body && !compact && <span className="text-muted-foreground">{n.body}</span>}
              <span className="text-muted-foreground text-xs">
                {formatDate(n.created_at, true)}
              </span>
            </>
          );
          const markRead = () => {
            if (!n.read_at) void api.markRead(n.id).then(reload);
          };
          return (
            <li key={n.id} className="flex flex-col gap-0.5">
              {n.link ? (
                <Link
                  href={n.link}
                  onClick={markRead}
                  className="flex flex-col gap-0.5 hover:opacity-80"
                >
                  {content}
                </Link>
              ) : (
                <button
                  type="button"
                  onClick={markRead}
                  className="flex flex-col gap-0.5 text-left"
                >
                  {content}
                </button>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
