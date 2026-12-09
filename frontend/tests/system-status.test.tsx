import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SystemStatus } from "@/features/dashboard/system-status";

afterEach(() => vi.unstubAllGlobals());

describe("SystemStatus", () => {
  it("renders healthy components", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          status: "ok",
          app: "SurveyHub",
          version: "0.1.0",
          environment: "test",
          components: {
            api: { status: "ok", detail: null },
            database: { status: "ok", detail: null },
          },
        }),
      }),
    );
    render(<SystemStatus />);
    expect(await screen.findByText("Backend API")).toBeInTheDocument();
    expect(screen.getAllByText("Healthy")).toHaveLength(2);
  });

  it("shows an error state when the API is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("Failed to fetch")));
    render(<SystemStatus />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Backend unreachable");
  });
});
