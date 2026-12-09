import { Suspense } from "react";

import { PageHeader } from "@/components/page-header";
import { LoadingState } from "@/components/states";
import { AutomationCenter } from "@/features/automation/automation-center";

export const metadata = { title: "Automation" };

export default function Page() {
  return (
    <>
      <PageHeader
        title="Automation Center"
        description="Scheduled checks per platform. Pause, resume, run now or stop any of them."
      />
      <Suspense fallback={<LoadingState />}>
        <AutomationCenter />
      </Suspense>
    </>
  );
}
