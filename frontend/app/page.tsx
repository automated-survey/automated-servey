import { CheckCircle2, Clock, ListChecks, Plug, Wallet } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { GettingStarted } from "@/features/dashboard/getting-started";
import { StatCard } from "@/features/dashboard/stat-card";
import { SystemStatus } from "@/features/dashboard/system-status";

export default function OverviewPage() {
  return (
    <>
      <PageHeader
        title="Overview"
        description="Your surveys, rewards and system status in one place."
        actions={<Badge variant="outline">Foundation build · no data connected yet</Badge>}
      />
      <section aria-label="Key figures" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <StatCard label="Platforms" value="3" hint="YouGov, Toluna, ySense (manual)" icon={Plug} />
        <StatCard label="Available surveys" value={null} icon={ListChecks} />
        <StatCard label="Completed" value={null} icon={CheckCircle2} />
        <StatCard label="Pending rewards" value={null} icon={Clock} />
        <StatCard label="Confirmed rewards" value={null} icon={Wallet} />
      </section>
      <section className="mt-4 grid gap-4 lg:grid-cols-2">
        <SystemStatus />
        <GettingStarted />
      </section>
    </>
  );
}
