# AI assistant

Backend-only integration with the Anthropic Claude API (`backend/app/ai`). The browser never sees
the API key.

## Setup
Set in `.env`:
```
ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-opus-5-5
```
With no key, `/api/v1/assistant/*` returns 503 and the UI shows a setup banner. Everything else works.

## Features
| Endpoint | What it does | Effort |
|---|---|---|
| `POST /assistant/translate` | Faithful EN→VI translation, notes on ambiguous terms | low |
| `POST /assistant/explain` | Translation, what is being asked, ambiguities, vocabulary, whether it needs personal experience | low |
| `POST /assistant/classify` | Categories (demographics … eligibility), sensitive/eligibility flags | low |
| `POST /assistant/draft` | Suggests wording **only** from verified profile facts and the user's own notes | medium |
| `POST /browser/runs/{id}/translate` | Every question on a captured survey page: EN→VI translation, translated options, a one-line explanation. One call per page, result kept with the run | low |
| `GET /assistant/status` | Whether AI is configured, model, whether profile sharing is on | – |

All calls use structured outputs (`messages.parse` with Pydantic schemas) and server-side refusal
fallbacks (`fallbacks: "default"`). Refusals, truncation, rate limits and auth failures map to a 502
with a plain message.

## Safeguards (enforced in code, not just in the prompt)
- **Eligibility and sensitive questions:** `draft` returns `blocked` without calling the model.
- **Opinions:** `draft` returns `needs_input` unless the user wrote their own view in notes.
- **No facts, no notes:** `needs_input` without calling the model.
- **Consent:** facts are sent only if the global "use my profile" switch is on **and** the fact is
  marked "AI may use" **and** it is active **and** its category matches the question.
- **Grounding check:** fact IDs the model claims to use are checked against what was sent; options
  not in the question are dropped; a "draft" with nothing grounded becomes `needs_input`.
- **Nothing is submitted.** The UI only shows text with a Copy button and a reminder to review.

## Data kept
`ai_interactions` stores metadata only: kind, model, input length, number of facts shared,
success/error type, token counts, time. No question text, answers, or fact values.

## Tests
The Claude API is never called in tests. `tests/fakes.py` provides a fake provider; `test_anthropic_provider.py`
checks the request shape and error mapping against a stubbed SDK client.
