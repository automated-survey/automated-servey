"use client";

import { BookmarkPlus, Languages } from "lucide-react";
import { type FormEvent, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form";
import {
  type BrowserRunDetail,
  type PageQuestion,
  QUESTION_CATEGORIES,
  type QuestionCategory,
  type QuestionTranslation,
  api,
} from "@/lib/api";
import { CATEGORY_LABELS } from "@/lib/format";

const SAVABLE = QUESTION_CATEGORIES.filter((c) => c !== "sensitive" && c !== "eligibility");

function errText(err: unknown): string {
  return err instanceof Error ? err.message : String(err);
}

/** Save the user's own answer for a question, so the next survey that asks it (or something
 * worded closely) proposes it for autofill. The user types the answer; nothing is guessed. */
export function SaveAnswerForm({ question }: { question: PageQuestion }) {
  const [value, setValue] = useState("");
  const [category, setCategory] = useState<QuestionCategory>("demographics");
  const [state, setState] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!value.trim()) return;
    setBusy(true);
    setState(null);
    try {
      await api.createFact({
        category,
        label: question.label.slice(0, 200),
        value: value.trim(),
        share_with_ai: false,
        is_sensitive: false,
        question_aliases: [question.label.slice(0, 500)],
      });
      setState({ ok: true, text: "Saved to My Profile. It will be offered next time." });
    } catch (err) {
      setState({ ok: false, text: errText(err) });
    } finally {
      setBusy(false);
    }
  }

  if (state?.ok) {
    return (
      <p role="status" className="text-xs text-emerald-400">
        {state.text}
      </p>
    );
  }
  return (
    <form onSubmit={submit} className="flex flex-wrap items-center gap-2" noValidate>
      {question.options.length > 0 ? (
        <Select
          aria-label={`Your answer to: ${question.label}`}
          className="h-8 w-auto"
          value={value}
          onChange={(e) => setValue(e.target.value)}
        >
          <option value="">Your answer…</option>
          {question.options.map((o) => (
            <option key={o} value={o}>
              {o}
            </option>
          ))}
        </Select>
      ) : (
        <Input
          aria-label={`Your answer to: ${question.label}`}
          className="h-8 w-48"
          placeholder="Your answer"
          value={value}
          onChange={(e) => setValue(e.target.value)}
        />
      )}
      <Select
        aria-label="Kind of question"
        className="h-8 w-auto"
        value={category}
        onChange={(e) => setCategory(e.target.value as QuestionCategory)}
      >
        {SAVABLE.map((c) => (
          <option key={c} value={c}>
            {CATEGORY_LABELS[c]}
          </option>
        ))}
      </Select>
      <Button size="sm" variant="outline" type="submit" disabled={busy || !value.trim()}>
        <BookmarkPlus className="size-4" aria-hidden /> Save my answer
      </Button>
      {state && !state.ok && (
        <span role="alert" className="text-xs text-red-400">
          {state.text}
        </span>
      )}
    </form>
  );
}

/** The survey's questions with a Vietnamese translation beside each one, and a way to save
 * your own answers for next time. */
export function QuestionHelper({
  run,
  onChanged,
}: {
  run: BrowserRunDetail;
  onChanged: () => void;
}) {
  const questions = run.captured?.questions ?? [];
  const [translations, setTranslations] = useState<QuestionTranslation[] | null>(
    run.captured?.translations?.items ?? null,
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState<string | null>(null);
  const byIndex = new Map((translations ?? []).map((t) => [t.index, t]));

  async function translate() {
    setBusy(true);
    setError(null);
    try {
      const res = await api.translateRun(run.id);
      setTranslations(res.items);
      onChanged();
    } catch (err) {
      setError(errText(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-medium">Questions on this page</h3>
        {!translations && (
          <Button size="sm" variant="outline" disabled={busy} onClick={() => void translate()}>
            <Languages className="size-4" aria-hidden />
            {busy ? "Translating…" : "Translate to Vietnamese"}
          </Button>
        )}
      </div>
      {error && (
        <p role="alert" className="mb-2 text-sm text-red-400">
          {error}
        </p>
      )}
      <ol className="flex flex-col gap-3">
        {questions.map((q, i) => {
          const t = byIndex.get(i);
          return (
            <li key={q.selector} className="border-border rounded-md border p-3">
              <div className="grid gap-3 md:grid-cols-2">
                <div>
                  <p className="text-sm font-medium">{q.label}</p>
                  {q.options.length > 0 && (
                    <p className="text-muted-foreground mt-1 text-xs">{q.options.join(" · ")}</p>
                  )}
                </div>
                {t && (
                  <div lang="vi" className="border-border md:border-l md:pl-3">
                    <p className="text-sm font-medium">{t.question_vi}</p>
                    {t.options_vi.length > 0 && (
                      <p className="text-muted-foreground mt-1 text-xs">
                        {t.options_vi.join(" · ")}
                      </p>
                    )}
                    <p className="text-muted-foreground mt-1 text-xs">{t.explanation_vi}</p>
                  </div>
                )}
              </div>
              <div className="mt-2">
                {q.answer_yourself ? (
                  <Badge variant="outline">Declaration: answer it yourself each time</Badge>
                ) : saving === q.selector ? (
                  <SaveAnswerForm question={q} />
                ) : (
                  <button
                    type="button"
                    className="text-primary text-xs hover:underline"
                    onClick={() => setSaving(q.selector)}
                  >
                    Save my answer for next time
                  </button>
                )}
              </div>
            </li>
          );
        })}
      </ol>
      <p className="text-muted-foreground mt-2 text-xs">
        Saved answers are offered for autofill on later surveys when the question matches, and you
        approve each one. You still answer and submit the survey yourself.
      </p>
    </div>
  );
}
