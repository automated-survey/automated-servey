"use client";

import { ErrorState, LoadingState } from "@/components/states";
import { api } from "@/lib/api";
import { useApi } from "@/lib/use-api";

import { SurveyForm, surveyToForm } from "./survey-form";

export function EditSurvey({ id }: { id: number }) {
  const survey = useApi((signal) => api.survey(id, signal), [id]);
  if (survey.state.kind === "loading") return <LoadingState />;
  if (survey.state.kind === "error") {
    return <ErrorState message={survey.state.message} onRetry={survey.reload} />;
  }
  return <SurveyForm initial={surveyToForm(survey.state.data)} surveyId={id} />;
}
