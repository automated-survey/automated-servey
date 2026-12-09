import { PageHeader } from "@/components/page-header";
import { Dashboard } from "@/features/dashboard/dashboard";

export default function OverviewPage() {
  return (
    <>
      <PageHeader
        title="Overview"
        description="Your surveys, rewards and system status in one place."
      />
      <Dashboard />
    </>
  );
}
