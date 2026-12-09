"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";

import { ErrorState, LoadingState } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { type Survey, type SurveyInput, api } from "@/lib/api";
import { useApi } from "@/lib/use-api";

export interface SurveyFormValues {
  platform_id: string;
  title: string;
  external_id: string;
  survey_url: string;
  estimated_reward: string;
  reward_currency: string;
  estimated_duration_minutes: string;
  /** Minutes you actually spent. Only editable once the survey exists. */
  time_spent_minutes: string;
  expires_at: string; // datetime-local value, local time
  description: string;
  status: "discovered" | "available";
}

export const EMPTY_FORM: SurveyFormValues = {
  platform_id: "",
  title: "",
  external_id: "",
  survey_url: "",
  estimated_reward: "",
  reward_currency: "USD",
  estimated_duration_minutes: "",
  time_spent_minutes: "",
  expires_at: "",
  description: "",
  status: "available",
};

function toLocalInput(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function surveyToForm(s: Survey): SurveyFormValues {
  return {
    platform_id: String(s.platform_id),
    title: s.title,
    external_id: s.external_id ?? "",
    survey_url: s.survey_url ?? "",
    estimated_reward: s.estimated_reward ?? "",
    reward_currency: s.reward_currency ?? "USD",
    estimated_duration_minutes: s.estimated_duration_minutes?.toString() ?? "",
    time_spent_minutes: s.time_spent_minutes?.toString() ?? "",
    expires_at: toLocalInput(s.expires_at),
    description: s.description ?? "",
    status: "available",
  };
}

/**
 * Convert form strings into an API payload. Empty fields become null (unknown), never 0.
 * Returns an error message instead when the form is invalid.
 */
export function formToInput(v: SurveyFormValues): SurveyInput | string {
  const platformId = Number(v.platform_id);
  if (!Number.isInteger(platformId) || platformId <= 0) return "Choose a platform.";
  if (!v.title.trim()) return "Title is required.";

  const reward = v.estimated_reward.trim();
  if (reward && !/^\d+(\.\d{1,2})?$/.test(reward)) {
    return "Reward must be a number with at most 2 decimals.";
  }
  const currency = v.reward_currency.trim().toUpperCase();
  if (reward && !currency) return "Add a currency for the reward.";

  const durationText = v.estimated_duration_minutes.trim();
  const duration = durationText ? Number(durationText) : null;
  if (duration !== null && (!Number.isInteger(duration) || duration <= 0)) {
    return "Duration must be a whole number of minutes.";
  }

  const spentText = v.time_spent_minutes.trim();
  const spent = spentText ? Number(spentText) : null;
  if (spent !== null && (!Number.isInteger(spent) || spent < 0 || spent > 1440)) {
    return "Time spent must be a whole number of minutes (0 to 1440).";
  }

  let expires: string | null = null;
  if (v.expires_at) {
    const d = new Date(v.expires_at);
    if (Number.isNaN(d.getTime())) return "Expiry date is not valid.";
    expires = d.toISOString();
  }

  return {
    platform_id: platformId,
    title: v.title.trim(),
    external_id: v.external_id.trim() || null,
    survey_url: v.survey_url.trim() || null,
    estimated_reward: reward || null,
    reward_currency: reward ? currency : null,
    estimated_duration_minutes: duration,
    time_spent_minutes: spent,
    expires_at: expires,
    description: v.description.trim() || null,
    status: v.status,
  };
}

export function SurveyForm({
  initial = EMPTY_FORM,
  surveyId,
}: {
  initial?: SurveyFormValues;
  /** When set, the form edits this survey instead of creating one. */
  surveyId?: number;
}) {
  const router = useRouter();
  const platforms = useApi((signal) => api.platforms(signal), []);
  const [values, setValues] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const editing = surveyId !== undefined;

  const set = <K extends keyof SurveyFormValues>(key: K, value: SurveyFormValues[K]) =>
    setValues((v) => ({ ...v, [key]: value }));

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const input = formToInput(values);
    if (typeof input === "string") {
      setError(input);
      return;
    }
    setSaving(true);
    setError(null);
    try {
      if (editing) {
        await api.updateSurvey(surveyId, {
          title: input.title,
          external_id: input.external_id,
          survey_url: input.survey_url,
          estimated_reward: input.estimated_reward,
          reward_currency: input.reward_currency,
          estimated_duration_minutes: input.estimated_duration_minutes,
          time_spent_minutes: input.time_spent_minutes,
          expires_at: input.expires_at,
          description: input.description,
        });
        router.push(`/surveys/${surveyId}`);
      } else {
        const { time_spent_minutes: _spent, ...createInput } = input;
        void _spent;
        const created = await api.createSurvey(createInput);
        router.push(`/surveys/${created.id}`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setSaving(false);
    }
  }

  if (platforms.state.kind === "loading") return <LoadingState />;
  if (platforms.state.kind === "error") {
    return <ErrorState message={platforms.state.message} onRetry={platforms.reload} />;
  }

  return (
    <Card>
      <CardContent className="pt-5">
        <form onSubmit={onSubmit} className="grid gap-4 md:grid-cols-2" noValidate>
          <Field label="Platform" htmlFor="platform_id">
            <Select
              id="platform_id"
              required
              disabled={editing}
              value={values.platform_id}
              onChange={(e) => set("platform_id", e.target.value)}
            >
              <option value="">Choose…</option>
              {platforms.state.data.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
          </Field>
          {!editing && (
            <Field label="Initial status" htmlFor="status">
              <Select
                id="status"
                value={values.status}
                onChange={(e) => set("status", e.target.value as SurveyFormValues["status"])}
              >
                <option value="available">Available</option>
                <option value="discovered">Discovered</option>
              </Select>
            </Field>
          )}
          <Field label="Title" htmlFor="title" className="md:col-span-2">
            <Input
              id="title"
              required
              maxLength={300}
              value={values.title}
              onChange={(e) => set("title", e.target.value)}
            />
          </Field>
          <Field label="Survey link" htmlFor="survey_url" hint="Optional. Used to spot duplicates.">
            <Input
              id="survey_url"
              type="url"
              placeholder="https://"
              value={values.survey_url}
              onChange={(e) => set("survey_url", e.target.value)}
            />
          </Field>
          <Field
            label="Platform's survey ID"
            htmlFor="external_id"
            hint="Optional. Must be unique on this platform."
          >
            <Input
              id="external_id"
              value={values.external_id}
              onChange={(e) => set("external_id", e.target.value)}
            />
          </Field>
          <div className="grid grid-cols-[1fr_7rem] gap-2">
            <Field
              label="Estimated reward"
              htmlFor="estimated_reward"
              hint="As shown by the platform. Leave empty if unknown."
            >
              <Input
                id="estimated_reward"
                inputMode="decimal"
                placeholder="e.g. 1.50"
                value={values.estimated_reward}
                onChange={(e) => set("estimated_reward", e.target.value)}
              />
            </Field>
            <Field label="Currency" htmlFor="reward_currency">
              <Input
                id="reward_currency"
                maxLength={16}
                value={values.reward_currency}
                onChange={(e) => set("reward_currency", e.target.value)}
              />
            </Field>
          </div>
          <Field label="Estimated duration (minutes)" htmlFor="estimated_duration_minutes">
            <Input
              id="estimated_duration_minutes"
              inputMode="numeric"
              value={values.estimated_duration_minutes}
              onChange={(e) => set("estimated_duration_minutes", e.target.value)}
            />
          </Field>
          {editing && (
            <Field
              label="Time you spent (minutes)"
              htmlFor="time_spent_minutes"
              hint="Used for your earnings-per-hour figure."
            >
              <Input
                id="time_spent_minutes"
                inputMode="numeric"
                value={values.time_spent_minutes}
                onChange={(e) => set("time_spent_minutes", e.target.value)}
              />
            </Field>
          )}
          <Field label="Expires" htmlFor="expires_at" hint="Optional. Your local time.">
            <Input
              id="expires_at"
              type="datetime-local"
              value={values.expires_at}
              onChange={(e) => set("expires_at", e.target.value)}
            />
          </Field>
          <Field label="Notes" htmlFor="description" className="md:col-span-2">
            <Textarea
              id="description"
              value={values.description}
              onChange={(e) => set("description", e.target.value)}
            />
          </Field>

          {error && (
            <p role="alert" className="text-sm text-red-400 md:col-span-2">
              {error}
            </p>
          )}
          <div className="flex gap-2 md:col-span-2">
            <Button type="submit" disabled={saving}>
              {saving ? "Saving…" : editing ? "Save changes" : "Add survey"}
            </Button>
            <Button type="button" variant="ghost" onClick={() => router.back()}>
              Cancel
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
