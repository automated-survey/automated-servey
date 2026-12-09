import { Suspense } from "react";

import { PageHeader } from "@/components/page-header";
import { LoadingState } from "@/components/states";
import { BrowserAssistant } from "@/features/browser/browser-assistant";

export const metadata = { title: "Browser assistant" };

export default function Page() {
  return (
    <>
      <PageHeader
        title="Browser assistant"
        description="Opens an allowlisted page, reads it and hands over to you. You submit every survey yourself."
      />
      <Suspense fallback={<LoadingState />}>
        <BrowserAssistant />
      </Suspense>
    </>
  );
}
