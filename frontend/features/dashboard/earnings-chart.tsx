import { SampleBadge } from "@/components/sample-badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { SAMPLE_CURRENCY, sampleEarnings } from "@/lib/mock/sample-data";

/** Stacked bars of confirmed + pending rewards per month. Uses SAMPLE data until Earnings exists. */
export function EarningsChart() {
  const max = Math.max(...sampleEarnings.map((p) => p.confirmed + p.pending));
  const fmt = (n: number) =>
    new Intl.NumberFormat("en-US", { style: "currency", currency: SAMPLE_CURRENCY }).format(n);

  return (
    <Card className="lg:col-span-2">
      <CardHeader className="flex-row items-start justify-between">
        <div>
          <CardTitle className="text-foreground">Earnings over time</CardTitle>
          <CardDescription>Confirmed and pending rewards by month.</CardDescription>
        </div>
        <SampleBadge />
      </CardHeader>
      <CardContent>
        <figure>
          <div className="flex h-40 gap-3" role="img" aria-label="Sample earnings chart">
            {sampleEarnings.map((p) => (
              <div key={p.month} className="flex h-full flex-1 flex-col items-center gap-1">
                <div className="flex w-full flex-1 items-end justify-center">
                  <div
                    className="flex w-full max-w-10 flex-col overflow-hidden rounded-sm"
                    style={{ height: `${((p.confirmed + p.pending) / max) * 100}%` }}
                    title={`${p.month}: ${fmt(p.confirmed)} confirmed, ${fmt(p.pending)} pending`}
                  >
                    <div className="bg-primary/35" style={{ flexGrow: p.pending }} />
                    <div className="bg-primary" style={{ flexGrow: p.confirmed }} />
                  </div>
                </div>
                <span className="text-muted-foreground text-xs">{p.month}</span>
              </div>
            ))}
          </div>
          <figcaption className="text-muted-foreground mt-3 flex gap-4 text-xs">
            <span className="flex items-center gap-1.5">
              <span className="bg-primary size-2.5 rounded-sm" /> Confirmed
            </span>
            <span className="flex items-center gap-1.5">
              <span className="bg-primary/35 size-2.5 rounded-sm" /> Pending
            </span>
          </figcaption>
        </figure>
      </CardContent>
    </Card>
  );
}
