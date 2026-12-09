import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { PlatformList } from "@/features/platforms/platform-list";

afterEach(() => vi.unstubAllGlobals());

const platform = {
  id: 1,
  slug: "yougov",
  name: "YouGov",
  website_url: "https://today.yougov.com",
  integration_mode: "manual",
  is_enabled: true,
  notes: null,
  connection_state: null,
  connection_detail: null,
  connection_checked_at: null,
};

const integration = {
  platform_id: 1,
  adapter: "ManualAdapter",
  mode: "manual",
  configured_mode: "manual",
  verified_integration: false,
  capabilities: ["manual_entry"],
  connection_state: null,
  connection_detail: null,
  connection_checked_at: null,
  report: {
    summary: "Manual or user-assisted only.",
    official_api: "No API for panel members found.",
    automation_terms: "No written permission found.",
    checked_on: "2026-12-09",
    sources: ["https://example.org/a"],
  },
};

describe("PlatformList", () => {
  it("shows the documented status and hides automatic modes without verified code", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => ({
        ok: true,
        status: 200,
        json: async () => (String(url).endsWith("/integration") ? integration : [platform]),
      })),
    );
    render(<PlatformList />);
    expect(await screen.findByText("No API for panel members found.")).toBeInTheDocument();
    expect(screen.getAllByText("Manual entry", { selector: "span" })).toHaveLength(2);
    const select = screen.getByLabelText("Mode for YouGov");
    expect(select.querySelectorAll("option")).toHaveLength(2);
    expect(screen.queryByRole("button", { name: /Find surveys/ })).not.toBeInTheDocument();
    expect(screen.getByText("source 1")).toHaveAttribute("href", "https://example.org/a");
  });
});
