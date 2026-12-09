"use client";

import { notFound } from "next/navigation";
import { use } from "react";

import { EditSurvey } from "@/features/surveys/edit-survey";
import { SurveyDetail } from "@/features/surveys/survey-detail";

/** Resolves the [id] route param, 404s on a bad id, and renders the requested view. */
export function SurveyRoute({
  params,
  view,
}: {
  params: Promise<{ id: string }>;
  view: "detail" | "edit";
}) {
  const { id } = use(params);
  const n = Number(id);
  if (!Number.isInteger(n) || n <= 0) notFound();
  return view === "detail" ? <SurveyDetail id={n} /> : <EditSurvey id={n} />;
}
