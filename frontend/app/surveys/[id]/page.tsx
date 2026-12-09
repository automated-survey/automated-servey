import { Suspense } from "react";

import { LoadingState } from "@/components/states";

import { SurveyRoute } from "./survey-id";

export default function SurveyPage({ params }: { params: Promise<{ id: string }> }) {
  return (
    <Suspense fallback={<LoadingState />}>
      <SurveyRoute params={params} view="detail" />
    </Suspense>
  );
}
