import { Suspense } from "react";

import { PageHeader } from "@/components/page-header";
import { LoadingState } from "@/components/states";

import { SurveyRoute } from "../survey-id";

export default function EditSurveyPage({ params }: { params: Promise<{ id: string }> }) {
  return (
    <>
      <PageHeader title="Edit survey" />
      <Suspense fallback={<LoadingState />}>
        <SurveyRoute params={params} view="edit" />
      </Suspense>
    </>
  );
}
