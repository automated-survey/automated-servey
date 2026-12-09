import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApprovalCard, isFinished } from "@/features/browser/browser-assistant";
import type { BrowserApproval } from "@/lib/api";

afterEach(() => vi.unstubAllGlobals());

const fill: BrowserApproval = {
  id: 7,
  run_id: 1,
  kind: "autofill",
  summary: "Fill 2 field(s) with values from My Profile. Nothing is submitted.",
  payload: {
    items: [
      {
        selector: "#city",
        field_label: "City",
        field_type: "text",
        fact_id: 1,
        fact_label: "City",
        value: "Hanoi",
      },
      {
        selector: "#country",
        field_label: "Country",
        field_type: "select",
        fact_id: 2,
        fact_label: "Country",
        value: "Vietnam",
        match: "similar",
      },
    ],
  },
  status: "pending",
  expires_at: "2026-12-09T08:00:00Z",
  decided_at: null,
  created_at: "2026-12-09T07:45:00Z",
};

describe("ApprovalCard", () => {
  it("shows exactly what will be filled and sends the decision", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ ...fill, status: "approved" }),
    });
    vi.stubGlobal("fetch", fetchMock);
    const onDecided = vi.fn();
    render(<ApprovalCard approval={fill} onDecided={onDecided} />);
    expect(screen.getByText("Hanoi")).toBeInTheDocument();
    expect(screen.getByText("Vietnam")).toBeInTheDocument();
    expect(screen.getByText(/Only the ticked fields are filled/)).toBeInTheDocument();
    expect(screen.getByText("similar wording, check it")).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText("Fill Country"));
    fireEvent.click(screen.getByRole("button", { name: "Fill 1 field" }));
    await waitFor(() => expect(onDecided).toHaveBeenCalled());
    expect(String(fetchMock.mock.calls[0][0])).toContain("/api/v1/browser/approvals/7/approve");
    expect(JSON.parse(String(fetchMock.mock.calls[0][1].body))).toEqual({ selectors: ["#city"] });
  });

  it("cannot approve with nothing ticked", () => {
    render(<ApprovalCard approval={fill} onDecided={() => {}} />);
    fireEvent.click(screen.getByLabelText("Fill City"));
    fireEvent.click(screen.getByLabelText("Fill Country"));
    expect(screen.getByRole("button", { name: "Fill 0 fields" })).toBeDisabled();
  });

  it("labels user steps as Continue / Stop", () => {
    render(
      <ApprovalCard
        approval={{ ...fill, kind: "user_action", payload: { page_kind: "captcha" } }}
        onDecided={() => {}}
      />,
    );
    expect(screen.getByRole("button", { name: "Continue" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Stop" })).toBeInTheDocument();
  });
});

describe("isFinished", () => {
  it("knows terminal statuses", () => {
    expect(isFinished("completed")).toBe(true);
    expect(isFinished("blocked")).toBe(true);
    expect(isFinished("waiting_for_user")).toBe(false);
  });
});
