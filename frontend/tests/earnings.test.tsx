import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { EarningsChart, monthLabel } from "@/features/earnings/earnings-chart";
import { NotificationList } from "@/features/notifications/notification-list";

afterEach(() => vi.unstubAllGlobals());

describe("monthLabel", () => {
  it("formats YYYY-MM as a short month", () => {
    expect(monthLabel("2026-12")).toBe("Dec 26");
    expect(monthLabel("2027-01")).toBe("Jan 27");
  });
});

describe("EarningsChart", () => {
  it("shows an empty state with no rewards", () => {
    render(<EarningsChart monthly={[]} />);
    expect(screen.getByText("No rewards recorded yet")).toBeInTheDocument();
  });

  it("charts one currency at a time and lets you switch", () => {
    render(
      <EarningsChart
        monthly={[
          { month: "2026-11", currency: "USD", confirmed: "2.00", pending: "1.00" },
          { month: "2026-12", currency: "USD", confirmed: "0.00", pending: "3.00" },
          { month: "2026-12", currency: "EUR", confirmed: "5.00", pending: "0.00" },
        ]}
      />,
    );
    expect(screen.getByRole("img", { name: "Rewards per month in USD" })).toBeInTheDocument();
    expect(screen.getByText("Nov 26")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Currency"), { target: { value: "EUR" } });
    expect(screen.getByRole("img", { name: "Rewards per month in EUR" })).toBeInTheDocument();
    expect(screen.queryByText("Nov 26")).not.toBeInTheDocument();
  });
});

describe("NotificationList", () => {
  it("lists notifications and marks unread ones", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => [
          {
            id: 1,
            kind: "record_reward",
            title: "Record the reward for Coffee",
            body: null,
            link: "/surveys/1",
            read_at: null,
            created_at: "2026-12-09T05:00:00Z",
          },
          {
            id: 2,
            kind: "reward_updated",
            title: "Reward confirmed",
            body: null,
            link: null,
            read_at: "2026-12-09T06:00:00Z",
            created_at: "2026-12-08T05:00:00Z",
          },
        ],
      }),
    );
    render(<NotificationList />);
    expect(await screen.findByText("Record the reward for Coffee")).toBeInTheDocument();
    expect(screen.getAllByLabelText("Unread")).toHaveLength(1);
    expect(screen.getByRole("button", { name: "Mark all read (1)" })).toBeInTheDocument();
  });

  it("shows an empty state", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => [] }),
    );
    render(<NotificationList />);
    expect(await screen.findByText("Nothing needs your attention")).toBeInTheDocument();
  });
});
