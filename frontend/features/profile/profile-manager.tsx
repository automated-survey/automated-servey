"use client";

import { Check, Plus, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";

import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { type FactInput, type ProfileFact, QUESTION_CATEGORIES, api } from "@/lib/api";
import { CATEGORY_LABELS, formatDate } from "@/lib/format";
import { useApi } from "@/lib/use-api";

function Toggle({
  checked,
  onChange,
  label,
  disabled,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  label: string;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={`relative h-5 w-9 shrink-0 rounded-full transition-colors disabled:opacity-50 ${checked ? "bg-primary" : "bg-secondary"}`}
    >
      <span
        className={`absolute top-0.5 size-4 rounded-full bg-white transition-transform ${checked ? "translate-x-4" : "translate-x-0.5"}`}
      />
    </button>
  );
}

const EMPTY: FactInput = {
  category: "demographics",
  label: "",
  value: "",
  share_with_ai: false,
  is_sensitive: false,
};

function AddFact({ onAdded }: { onAdded: () => void }) {
  const [v, setV] = useState<FactInput>(EMPTY);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!v.label.trim() || !v.value.trim()) {
      setError("Fill in both what it is and the value.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.createFact(v);
      setV(EMPTY);
      onAdded();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="grid gap-3 md:grid-cols-[10rem_1fr_1fr_auto]" noValidate>
      <Field label="Category" htmlFor="fact-category">
        <Select
          id="fact-category"
          value={v.category}
          onChange={(e) => setV({ ...v, category: e.target.value as FactInput["category"] })}
        >
          {QUESTION_CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {CATEGORY_LABELS[c]}
            </option>
          ))}
        </Select>
      </Field>
      <Field label="What it is" htmlFor="fact-label">
        <Input
          id="fact-label"
          placeholder="e.g. Household size"
          value={v.label}
          onChange={(e) => setV({ ...v, label: e.target.value })}
        />
      </Field>
      <Field label="Value" htmlFor="fact-value">
        <Input
          id="fact-value"
          placeholder="e.g. 3 people"
          value={v.value}
          onChange={(e) => setV({ ...v, value: e.target.value })}
        />
      </Field>
      <div className="flex items-end">
        <Button type="submit" disabled={busy}>
          <Plus className="size-4" aria-hidden /> Add
        </Button>
      </div>
      <div className="flex flex-wrap gap-4 text-sm md:col-span-4">
        <label className="flex items-center gap-2">
          <Toggle
            label="Allow AI to use this fact"
            checked={v.share_with_ai}
            onChange={(x) => setV({ ...v, share_with_ai: x })}
          />
          Allow AI to use it
        </label>
        <label className="flex items-center gap-2">
          <Toggle
            label="Mark as sensitive"
            checked={v.is_sensitive}
            onChange={(x) => setV({ ...v, is_sensitive: x })}
          />
          Sensitive
        </label>
      </div>
      {error && (
        <p role="alert" className="text-sm text-red-400 md:col-span-4">
          {error}
        </p>
      )}
    </form>
  );
}

/** Question wordings this answer is for. Autofill offers the fact when a survey asks one of
 * them, or something worded very closely. */
function AliasEditor({
  fact,
  onSave,
}: {
  fact: ProfileFact;
  onSave: (aliases: string[]) => Promise<void>;
}) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(fact.question_aliases.join("\n"));
  const aliases = fact.question_aliases;
  if (!editing) {
    return (
      <p className="text-muted-foreground mt-1 text-xs">
        {aliases.length > 0 ? `Also used for: ${aliases.join(" · ")} ` : ""}
        <button
          type="button"
          className="text-primary hover:underline"
          onClick={() => setEditing(true)}
        >
          {aliases.length > 0 ? "Edit question wordings" : "Add question wordings"}
        </button>
      </p>
    );
  }
  return (
    <div className="mt-2 flex flex-col gap-2">
      <Textarea
        aria-label={`Question wordings for ${fact.label}`}
        placeholder="One question per line, as surveys ask it"
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      <div className="flex gap-2">
        <Button
          size="sm"
          onClick={() =>
            void onSave(
              text
                .split("\n")
                .map((l) => l.trim())
                .filter(Boolean),
            ).then(() => setEditing(false))
          }
        >
          Save wordings
        </Button>
        <Button size="sm" variant="outline" onClick={() => setEditing(false)}>
          Cancel
        </Button>
      </div>
    </div>
  );
}

function FactRow({ fact, onChanged }: { fact: ProfileFact; onChanged: () => void }) {
  const [error, setError] = useState<string | null>(null);
  const run = async (fn: () => Promise<unknown>) => {
    setError(null);
    try {
      await fn();
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3 text-sm">
      <div className="min-w-48 flex-1">
        <p className="font-medium">
          {fact.label}
          {fact.is_sensitive && (
            <Badge variant="warning" className="ml-2">
              Sensitive
            </Badge>
          )}
          {!fact.is_active && (
            <Badge variant="outline" className="ml-2">
              Inactive
            </Badge>
          )}
        </p>
        <p className="text-muted-foreground">{fact.value}</p>
        <p className="text-muted-foreground text-xs">
          {CATEGORY_LABELS[fact.category]} · confirmed {formatDate(fact.last_confirmed_at)}
        </p>
        <AliasEditor
          fact={fact}
          onSave={(aliases) => run(() => api.updateFact(fact.id, { question_aliases: aliases }))}
        />
      </div>
      <label className="text-muted-foreground flex items-center gap-2 text-xs">
        <Toggle
          label={`Allow AI to use ${fact.label}`}
          checked={fact.share_with_ai}
          onChange={(x) => void run(() => api.updateFact(fact.id, { share_with_ai: x }))}
        />
        AI may use
      </label>
      <Button
        variant="ghost"
        size="sm"
        onClick={() => void run(() => api.confirmFact(fact.id))}
        title="Mark as still true today"
      >
        <Check className="size-4" aria-hidden /> Still true
      </Button>
      <Button
        variant="ghost"
        size="sm"
        aria-label={`Delete ${fact.label}`}
        onClick={() => void run(() => api.deleteFact(fact.id))}
      >
        <Trash2 className="size-4" aria-hidden />
      </Button>
      {error && <p className="w-full text-red-400">{error}</p>}
    </li>
  );
}

export function ProfileManager() {
  const settings = useApi((s) => api.profileSettings(s), []);
  const facts = useApi((s) => api.facts(s), []);
  const [saving, setSaving] = useState(false);

  return (
    <div className="flex flex-col gap-4">
      <Card>
        <CardHeader>
          <CardTitle className="text-foreground">AI and your data</CardTitle>
          <CardDescription>
            When this is off, no fact about you is ever sent to the AI. When it is on, only facts
            you mark &quot;AI may use&quot;, and only those related to the question, are sent.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {settings.state.kind === "loading" && <LoadingState />}
          {settings.state.kind === "error" && (
            <ErrorState message={settings.state.message} onRetry={settings.reload} />
          )}
          {settings.state.kind === "ready" && (
            <label className="flex items-center gap-3 text-sm">
              <Toggle
                label="Allow the AI assistant to use my profile"
                checked={settings.state.data.ai_profile_sharing}
                disabled={saving}
                onChange={async (x) => {
                  setSaving(true);
                  try {
                    await api.updateProfileSettings({ ai_profile_sharing: x });
                    settings.reload();
                  } finally {
                    setSaving(false);
                  }
                }}
              />
              Allow the AI assistant to use my profile
            </label>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-foreground">Verified facts</CardTitle>
          <CardDescription>
            Only add things that are true. Keep it to what surveys usually ask; skip anything you
            would not want stored.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <AddFact onAdded={facts.reload} />
          {facts.state.kind === "loading" && <LoadingState />}
          {facts.state.kind === "error" && (
            <ErrorState message={facts.state.message} onRetry={facts.reload} />
          )}
          {facts.state.kind === "ready" &&
            (facts.state.data.length === 0 ? (
              <EmptyState
                title="No facts yet"
                description="Add facts like household size or job so the assistant can help word answers from real information."
              />
            ) : (
              <ul className="divide-border divide-y">
                {facts.state.data.map((f) => (
                  <FactRow key={f.id} fact={f} onChanged={facts.reload} />
                ))}
              </ul>
            ))}
        </CardContent>
      </Card>
    </div>
  );
}
