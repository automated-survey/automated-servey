import { PageHeader } from "@/components/page-header";
import { SurveyForm } from "@/features/surveys/survey-form";

export const metadata = { title: "Add survey" };

export default function NewSurveyPage() {
  return (
    <>
      <PageHeader
        title="Add survey"
        description="Record a survey you found on a platform. Leave anything you don't know empty."
      />
      <SurveyForm />
    </>
  );
}
