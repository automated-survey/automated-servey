import { Suspense } from "react";

import { PageHeader } from "@/components/page-header";
import { LoadingState } from "@/components/states";
import { SurveyList } from "@/features/surveys/survey-list";

export const metadata = { title: "Surveys" };

export default function SurveysPage() {
  return (
    <>
      <PageHeader title="Surveys" description="Every survey you are tracking, from any platform." />
      <Suspense fallback={<LoadingState label="Loading surveys…" />}>
        <SurveyList />
      </Suspense>
    </>
  );
}
