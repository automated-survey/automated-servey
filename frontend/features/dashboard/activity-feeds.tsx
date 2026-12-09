import { SampleBadge } from "@/components/sample-badge";
import { Badge, type BadgeVariant } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { formatDate } from "@/lib/format";
import { sampleAutomation, sampleNotifications } from "@/lib/mock/sample-data";

const RESULT_VARIANT: Record<(typeof sampleAutomation)[number]["result"], BadgeVariant> = {
  succeeded: "success",
  skipped: "outline",
  failed: "danger",
};

export function AutomationActivity() {
  return (
    <Card>
      <CardHeader className="flex-row items-start justify-between">
        <div>
          <CardTitle className="text-foreground">Automation activity</CardTitle>
          <CardDescription>Workflow runs will appear here.</CardDescription>
        </div>
        <SampleBadge />
      </CardHeader>
      <CardContent>
        <ul className="flex flex-col gap-3 text-sm">
          {sampleAutomation.map((a) => (
            <li key={a.id} className="flex flex-col gap-0.5">
              <div className="flex items-center justify-between gap-2">
                <span>
                  {a.workflow} · <span className="text-muted-foreground">{a.platform}</span>
                </span>
                <Badge variant={RESULT_VARIANT[a.result]}>{a.result}</Badge>
              </div>
              <span className="text-muted-foreground text-xs">
                {formatDate(a.at, true)} · {a.detail}
              </span>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

export function Notifications() {
  return (
    <Card>
      <CardHeader className="flex-row items-start justify-between">
        <div>
          <CardTitle className="text-foreground">Notifications</CardTitle>
          <CardDescription>Things that need your attention.</CardDescription>
        </div>
        <SampleBadge />
      </CardHeader>
      <CardContent>
        <ul className="flex flex-col gap-3 text-sm">
          {sampleNotifications.map((n) => (
            <li key={n.id} className="flex flex-col gap-0.5">
              <span className="font-medium">{n.title}</span>
              <span className="text-muted-foreground">{n.body}</span>
              <span className="text-muted-foreground text-xs">{formatDate(n.at, true)}</span>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
