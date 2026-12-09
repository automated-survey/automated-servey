import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AssistantWorkspace, splitQuestion } from "@/features/assistant/assistant-workspace";

afterEach(() => vi.unstubAllGlobals());

describe("splitQuestion", () => {
  it("takes the first line as the question and the rest as options", () => {
    expect(splitQuestion("How old are you?\n- 18-24\n2) 25-34\n\n• 35+")).toEqual({
      question: "How old are you?",
      options: ["18-24", "25-34", "35+"],
    });
  });

  it("handles empty input", () => {
    expect(splitQuestion("  \n ")).toEqual({ question: "", options: [] });
  });
});

function routeFetch(routes: Record<string, unknown>) {
  const fn = vi.fn(async (url: string, init?: RequestInit) => {
    void init;
    const key = Object.keys(routes).find((k) => url.endsWith(k));
    if (!key) throw new Error(`unexpected ${url}`);
    return { ok: true, status: 200, json: async () => routes[key] };
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

describe("AssistantWorkspace", () => {
  it("warns when AI is not configured and disables actions", async () => {
    routeFetch({
      "/assistant/status": { configured: false, model: null, profile_sharing_enabled: false },
    });
    render(<AssistantWorkspace />);
    expect(await screen.findByRole("alert")).toHaveTextContent("ANTHROPIC_API_KEY");
    expect(screen.getByRole("button", { name: /Translate/ })).toBeDisabled();
  });

  it("shows a blocked draft and says nothing was sent", async () => {
    const fn = routeFetch({
      "/assistant/status": { configured: true, model: "m", profile_sharing_enabled: true },
      "/assistant/classify": {
        primary: "eligibility",
        categories: ["eligibility"],
        requires_personal_experience: true,
        is_sensitive: false,
        is_eligibility: true,
        reason: "screening",
      },
      "/assistant/draft": {
        status: "blocked",
        suggested_answer: null,
        selected_options: [],
        based_on_facts: [],
        facts_shared: [],
        missing_information: [],
        message: "Eligibility and sensitive questions must be answered by you directly.",
        ai_called: false,
      },
    });
    render(<AssistantWorkspace />);
    await userEvent.type(await screen.findByLabelText("Survey question"), "Are you over 18?");
    await userEvent.click(screen.getByRole("button", { name: /Suggest wording/ }));
    const result = await screen.findByTestId("draft-result");
    expect(result).toHaveTextContent("Answer this yourself");
    expect(result).toHaveTextContent("Nothing was sent to the AI.");
    const draftCall = fn.mock.calls.find(([u]) => String(u).endsWith("/assistant/draft"));
    expect(JSON.parse(draftCall?.[1]?.body as string).categories).toEqual(["eligibility"]);
  });
});
