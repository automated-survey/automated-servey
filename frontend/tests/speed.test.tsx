import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { QuestionHelper } from "@/features/browser/question-helper";
import { BestSurveys } from "@/features/dashboard/best-surveys";
import type { BrowserRunDetail } from "@/lib/api";
import { formatRate } from "@/lib/format";

afterEach(() => vi.unstubAllGlobals());

const run: BrowserRunDetail = {
  id: 3,
  start_url: "http://127.0.0.1:8765/survey",
  survey_id: null,
  status: "completed",
  step: null,
  page_kind: "survey",
  current_url: null,
  captured: {
    title: "Coffee",
    questions: [
      { selector: "#city", label: "City", type: "text", options: [] },
      {
        selector: "#hh",
        label: "How many people live in your household?",
        type: "radio",
        options: ["1", "2", "3"],
      },
      {
        selector: "#d",
        label: "I confirm I am over 18",
        type: "text",
        options: [],
        answer_yourself: true,
      },
    ],
  },
  error: null,
  cancel_requested: false,
  created_at: "2026-12-09T09:00:00Z",
  started_at: null,
  finished_at: null,
  logs: [],
  approvals: [],
};

function stub(handler: (url: string, init?: RequestInit) => unknown) {
  const fn = vi.fn(async (url: string, init?: RequestInit) => ({
    ok: true,
    status: 200,
    json: async () => handler(String(url), init),
  }));
  vi.stubGlobal("fetch", fn);
  return fn;
}

describe("QuestionHelper", () => {
  it("shows the Vietnamese translation next to each question", async () => {
    stub(() => ({
      items: [
        {
          index: 1,
          question_vi: "Nhà bạn có mấy người?",
          options_vi: ["1", "2", "3"],
          explanation_vi: "Số người sống cùng.",
        },
      ],
    }));
    const onChanged = vi.fn();
    render(<QuestionHelper run={run} onChanged={onChanged} />);
    fireEvent.click(screen.getByRole("button", { name: /Translate to Vietnamese/ }));
    expect(await screen.findByText("Nhà bạn có mấy người?")).toBeInTheDocument();
    expect(screen.getByText("Số người sống cùng.")).toBeInTheDocument();
    expect(onChanged).toHaveBeenCalled();
  });

  it("saves the user's own answer with the question as its wording", async () => {
    const fetchMock = stub(() => ({ id: 9 }));
    render(<QuestionHelper run={run} onChanged={() => {}} />);
    // Declarations can't be saved.
    expect(screen.getByText(/Declaration: answer it yourself/)).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Save my answer for next time" })).toHaveLength(2);

    fireEvent.click(screen.getAllByRole("button", { name: "Save my answer for next time" })[1]);
    fireEvent.change(screen.getByLabelText(/Your answer to: How many people/), {
      target: { value: "3" },
    });
    fireEvent.change(screen.getByLabelText("Kind of question"), { target: { value: "household" } });
    fireEvent.click(screen.getByRole("button", { name: /Save my answer$/ }));
    expect(await screen.findByText(/Saved to My Profile/)).toBeInTheDocument();
    const body = JSON.parse(String(fetchMock.mock.calls[0][1]?.body));
    expect(body).toMatchObject({
      category: "household",
      label: "How many people live in your household?",
      value: "3",
      share_with_ai: false,
      question_aliases: ["How many people live in your household?"],
    });
  });
});

describe("BestSurveys", () => {
  it("lists open surveys with their rate", async () => {
    stub(() => [
      {
        id: 1,
        title: "Quick one",
        platform: { name: "Toluna" },
        estimated_reward: "0.50",
        reward_currency: "USD",
        estimated_duration_minutes: 5,
        reward_per_minute: "0.1000",
      },
    ]);
    render(<BestSurveys />);
    expect(await screen.findByText("Quick one")).toBeInTheDocument();
    expect(screen.getByText("0.1 USD/min")).toBeInTheDocument();
  });
});

describe("formatRate", () => {
  it("shows missing and small rates", () => {
    expect(formatRate(null, "USD")).toBe("—");
    expect(formatRate("0.0125", "USD")).toBe("0.013 USD/min");
    expect(formatRate("50", "POINTS")).toBe("50 POINTS/min");
  });
});
