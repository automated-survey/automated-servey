"use client";

import { AlertTriangle, BookOpen, Copy, Languages, PenLine, Tags } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { ErrorState, LoadingState } from "@/components/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, Textarea } from "@/components/ui/form";
import {
  type ClassificationResult,
  type DraftResponse,
  type ExplanationResult,
  type TranslationResult,
  api,
} from "@/lib/api";
import { CATEGORY_LABELS } from "@/lib/format";
import { useApi } from "@/lib/use-api";

type Busy = "translate" | "explain" | "classify" | "draft" | null;

/** Split pasted text into question + options: lines after the first non-empty line are options. */
export function splitQuestion(raw: string): { question: string; options: string[] } {
  const lines = raw
    .split(/\r?\n/)
    .map((l) => l.replace(/^\s*(?:[-*•]|\(?[a-zA-Z0-9]{1,2}[.)])\s+/, "").trim())
    .filter(Boolean);
  return { question: lines[0] ?? "", options: lines.slice(1) };
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h3 className="text-muted-foreground mb-1 text-xs font-medium uppercase">{title}</h3>
      <div className="text-sm">{children}</div>
    </div>
  );
}

export function AssistantWorkspace() {
  const status = useApi((s) => api.assistantStatus(s), []);
  const [raw, setRaw] = useState("");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState<Busy>(null);
  const [error, setError] = useState<string | null>(null);
  const [translation, setTranslation] = useState<TranslationResult | null>(null);
  const [explanation, setExplanation] = useState<ExplanationResult | null>(null);
  const [classification, setClassification] = useState<ClassificationResult | null>(null);
  const [draft, setDraft] = useState<DraftResponse | null>(null);
  const [copied, setCopied] = useState(false);

  const { question, options } = splitQuestion(raw);
  const empty = !question;

  async function run<T>(kind: Exclude<Busy, null>, fn: () => Promise<T>, set: (v: T) => void) {
    setBusy(kind);
    setError(null);
    try {
      set(await fn());
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  }

  async function runDraft() {
    let cls = classification;
    if (!cls) {
      setBusy("classify");
      try {
        cls = await api.classify({ question, options });
        setClassification(cls);
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err));
        setBusy(null);
        return;
      }
    }
    await run(
      "draft",
      () => api.draft({ question, options, categories: cls.categories, user_notes: notes || null }),
      setDraft,
    );
  }

  const reset = (v: string) => {
    setRaw(v);
    setTranslation(null);
    setExplanation(null);
    setClassification(null);
    setDraft(null);
  };

  if (status.state.kind === "loading") return <LoadingState />;
  if (status.state.kind === "error") {
    return <ErrorState message={status.state.message} onRetry={status.reload} />;
  }
  const s = status.state.data;

  return (
    <div className="flex flex-col gap-4">
      {!s.configured && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-sm text-amber-200"
        >
          <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
          AI is not set up. Add ANTHROPIC_API_KEY to the backend .env and restart it.
        </div>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        {/* Left: original */}
        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Original question</CardTitle>
            <CardDescription>
              Paste the question on the first line and each answer option on its own line.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            <Textarea
              aria-label="Survey question"
              className="min-h-40 font-mono text-xs"
              placeholder={"How many people live in your household?\n1\n2\n3\n4 or more"}
              value={raw}
              onChange={(e) => reset(e.target.value)}
            />
            <div className="flex flex-wrap gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={empty || busy !== null || !s.configured}
                onClick={() => void run("translate", () => api.translate(raw), setTranslation)}
              >
                <Languages className="size-4" aria-hidden />
                {busy === "translate" ? "Translating…" : "Translate"}
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={empty || busy !== null || !s.configured}
                onClick={() =>
                  void run("explain", () => api.explain({ question, options }), setExplanation)
                }
              >
                <BookOpen className="size-4" aria-hidden />
                {busy === "explain" ? "Explaining…" : "Explain"}
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={empty || busy !== null || !s.configured}
                onClick={() =>
                  void run("classify", () => api.classify({ question, options }), setClassification)
                }
              >
                <Tags className="size-4" aria-hidden />
                {busy === "classify" ? "Classifying…" : "Classify"}
              </Button>
            </div>
            {options.length > 0 && (
              <p className="text-muted-foreground text-xs">
                {options.length} answer option{options.length === 1 ? "" : "s"} detected.
              </p>
            )}
            {error && (
              <p role="alert" className="text-sm text-red-400">
                {error}
              </p>
            )}
          </CardContent>
        </Card>

        {/* Right: understanding */}
        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Bản dịch và giải thích</CardTitle>
            <CardDescription>Vietnamese translation and explanation.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            {!translation && !explanation && !classification && (
              <p className="text-muted-foreground text-sm">
                Results appear here. Nothing is answered or submitted for you.
              </p>
            )}
            {translation && (
              <Section title="Translation">
                <p className="whitespace-pre-wrap">{translation.translation}</p>
                {translation.notes.length > 0 && (
                  <ul className="text-muted-foreground mt-2 list-disc pl-5">
                    {translation.notes.map((n) => (
                      <li key={n}>{n}</li>
                    ))}
                  </ul>
                )}
              </Section>
            )}
            {explanation && (
              <>
                {!translation && (
                  <Section title="Translation">
                    <p className="whitespace-pre-wrap">{explanation.translation}</p>
                  </Section>
                )}
                <Section title="What is being asked">
                  <p>{explanation.what_is_being_asked}</p>
                </Section>
                {explanation.ambiguities.length > 0 && (
                  <Section title="Watch out for">
                    <ul className="list-disc pl-5">
                      {explanation.ambiguities.map((a) => (
                        <li key={a}>{a}</li>
                      ))}
                    </ul>
                  </Section>
                )}
                {explanation.vocabulary.length > 0 && (
                  <Section title="Vocabulary">
                    <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
                      {explanation.vocabulary.map((v) => (
                        <div key={v.term} className="contents">
                          <dt className="font-medium">{v.term}</dt>
                          <dd className="text-muted-foreground">{v.meaning_vi}</dd>
                        </div>
                      ))}
                    </dl>
                  </Section>
                )}
              </>
            )}
            {classification && (
              <Section title="Question type">
                <div className="flex flex-wrap gap-1.5">
                  {classification.categories.map((c) => (
                    <Badge
                      key={c}
                      variant={c === "sensitive" || c === "eligibility" ? "warning" : "info"}
                    >
                      {CATEGORY_LABELS[c]}
                    </Badge>
                  ))}
                  {classification.requires_personal_experience && (
                    <Badge variant="outline">Needs your own experience</Badge>
                  )}
                </div>
                <p className="text-muted-foreground mt-1">{classification.reason}</p>
              </Section>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Draft */}
      <Card>
        <CardHeader>
          <CardTitle className="text-foreground">Help me word my answer</CardTitle>
          <CardDescription>
            Uses only facts you verified in{" "}
            <Link href="/profile" className="text-primary hover:underline">
              My Profile
            </Link>{" "}
            {s.profile_sharing_enabled ? "(sharing is on)" : "(sharing is off)"} and your notes
            below. You review and submit the answer yourself.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <Field
            label="Your notes (optional)"
            htmlFor="notes"
            hint="Your own answer or opinion, in any language."
          >
            <Textarea id="notes" value={notes} onChange={(e) => setNotes(e.target.value)} />
          </Field>
          <div>
            <Button
              disabled={empty || busy !== null || !s.configured}
              onClick={() => void runDraft()}
            >
              <PenLine className="size-4" aria-hidden />
              {busy === "draft" || (busy === "classify" && !classification)
                ? "Working…"
                : "Suggest wording"}
            </Button>
          </div>
          {draft && (
            <div
              className="border-border flex flex-col gap-2 rounded-lg border p-4 text-sm"
              data-testid="draft-result"
            >
              <div className="flex items-center gap-2">
                <Badge
                  variant={
                    draft.status === "draft"
                      ? "success"
                      : draft.status === "blocked"
                        ? "danger"
                        : "warning"
                  }
                >
                  {draft.status === "draft"
                    ? "Suggestion"
                    : draft.status === "blocked"
                      ? "Answer this yourself"
                      : "Need more information"}
                </Badge>
                <span className="text-muted-foreground">{draft.message}</span>
              </div>
              {draft.suggested_answer && (
                <div className="flex items-start gap-2">
                  <p className="bg-accent flex-1 rounded-md p-3 whitespace-pre-wrap">
                    {draft.suggested_answer}
                  </p>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={async () => {
                      await navigator.clipboard.writeText(draft.suggested_answer ?? "");
                      setCopied(true);
                      setTimeout(() => setCopied(false), 1500);
                    }}
                  >
                    <Copy className="size-4" aria-hidden /> {copied ? "Copied" : "Copy"}
                  </Button>
                </div>
              )}
              {draft.selected_options.length > 0 && (
                <p>
                  Matching option{draft.selected_options.length > 1 ? "s" : ""}:{" "}
                  <strong>{draft.selected_options.join(", ")}</strong>
                </p>
              )}
              {draft.based_on_facts.length > 0 && (
                <p className="text-muted-foreground">
                  Based on: {draft.based_on_facts.map((f) => f.label).join(", ")}
                </p>
              )}
              {draft.missing_information.length > 0 && (
                <div>
                  <p className="text-muted-foreground">Missing:</p>
                  <ul className="list-disc pl-5">
                    {draft.missing_information.map((m) => (
                      <li key={m}>{m}</li>
                    ))}
                  </ul>
                </div>
              )}
              <p className="text-muted-foreground text-xs">
                {draft.ai_called
                  ? `Facts sent to the AI: ${draft.facts_shared.length ? draft.facts_shared.map((f) => f.label).join(", ") : "none"}.`
                  : "Nothing was sent to the AI."}
              </p>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
