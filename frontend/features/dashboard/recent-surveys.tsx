"use client";

import Link from "next/link";

import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { SurveyTable } from "@/features/surveys/survey-table";
import { api } from "@/lib/api";
import { useApi } from "@/lib/use-api";

export function RecentSurveys() {
  const { state, reload } = useApi(
    (signal) => api.surveys({ sort: "updated_at", order: "desc", page_size: 5 }, signal),
    [],
  );

  return (
    <Card className="lg:col-span-2">
      <CardHeader className="flex-row items-center justify-between">
        <CardTitle className="text-foreground">Recent surveys</CardTitle>
        <Link href="/surveys" className="text-primary text-xs hover:underline">
          View all
        </Link>
      </CardHeader>
      <CardContent>
        {state.kind === "loading" && <LoadingState />}
        {state.kind === "error" && <ErrorState message={state.message} onRetry={reload} />}
        {state.kind === "ready" &&
          (state.data.items.length === 0 ? (
            <EmptyState
              title="No surveys yet"
              description="Add the surveys you find on your platforms to track them here."
              action={
                <Link href="/surveys/new" className={buttonVariants({ size: "sm" })}>
                  Add survey
                </Link>
              }
            />
          ) : (
            <SurveyTable surveys={state.data.items} compact />
          ))}
      </CardContent>
    </Card>
  );
}
