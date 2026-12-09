import { CheckCircle2, Circle } from "lucide-react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const STEPS: { label: string; done: boolean }[] = [
  { label: "Foundation: app shell, API, database", done: true },
  { label: "Survey management and earnings records", done: false },
  { label: "AI translation and question explanations", done: false },
  { label: "Browser assistant with approval checkpoints", done: false },
  { label: "Platform adapters (manual fallback first)", done: false },
];

export function GettingStarted() {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-foreground">Roadmap</CardTitle>
        <CardDescription>What this dashboard will grow into, phase by phase.</CardDescription>
      </CardHeader>
      <CardContent>
        <ol className="flex flex-col gap-2 text-sm">
          {STEPS.map((s) => (
            <li key={s.label} className="flex items-center gap-2">
              {s.done ? (
                <CheckCircle2 className="size-4 text-emerald-400" aria-label="Done" />
              ) : (
                <Circle className="text-muted-foreground size-4" aria-label="Planned" />
              )}
              <span className={s.done ? "" : "text-muted-foreground"}>{s.label}</span>
            </li>
          ))}
        </ol>
      </CardContent>
    </Card>
  );
}
