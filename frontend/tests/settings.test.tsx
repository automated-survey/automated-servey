import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SettingsPanel } from "@/features/settings/settings-panel";
import { describeCounts } from "@/features/settings/labels";
import { TOKEN_STORAGE_KEY, api, authHeaders } from "@/lib/api";

const settings = {
  app: { name: "Survey Hub", version: "0.8.0", env: "development" },
  security: {
    api_token_set: true,
    secret_key_is_default: true,
    allowed_hosts: ["localhost"],
    cors_origins: ["http://localhost:3000"],
  },
  ai: { configured: false, model: "claude-opus-5-5", profile_sharing: false },
  browser: { enabled: true, headless: true, allowed_hosts: ["127.0.0.1"] },
  scheduler: { enabled: false, tick_seconds: 30 },
  retention_days: 90,
  database_revision: "0007",
};

type Call = { url: string; init?: RequestInit };

function stubFetch(calls: Call[]) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url: String(url), init });
      const u = String(url);
      const body = u.endsWith("/settings")
        ? settings
        : u.endsWith("/privacy/summary")
          ? { surveys: 3, profile_facts: 2 }
          : u.endsWith("/privacy/delete")
            ? { ai_interactions: 4 }
            : {};
      return { ok: true, status: 200, json: async () => body };
    }),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.localStorage.clear();
});

describe("access token", () => {
  it("is sent as a bearer header only when saved", async () => {
    expect(authHeaders()).toEqual({});
    window.localStorage.setItem(TOKEN_STORAGE_KEY, "abc");
    const calls: Call[] = [];
    stubFetch(calls);
    await api.privacySummary();
    expect((calls[0].init?.headers as Record<string, string>).Authorization).toBe("Bearer abc");
  });

  it("explains a 401", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({ ok: false, status: 401, json: async () => ({}) })),
    );
    await expect(api.appSettings()).rejects.toThrow(/access token/);
  });
});

describe("SettingsPanel", () => {
  it("shows status and needs a typed confirmation before deleting", async () => {
    const calls: Call[] = [];
    stubFetch(calls);
    const user = userEvent.setup();
    render(<SettingsPanel />);

    expect(await screen.findByText("Default, change it")).toBeInTheDocument();
    expect(screen.getByText("No API key")).toBeInTheDocument();
    expect(await screen.findByText("Profile facts")).toBeInTheDocument();
    expect(screen.getByText(/older than 90 days/)).toBeInTheDocument();

    const del = screen.getByRole("button", { name: /Delete AI usage history/ });
    expect(del).toBeDisabled();
    await user.type(screen.getByLabelText(/Type "DELETE"/), "delete");
    expect(del).toBeDisabled();
    await user.clear(screen.getByLabelText(/Type "DELETE"/));
    await user.type(screen.getByLabelText(/Type "DELETE"/), "DELETE");
    await user.click(del);

    const sent = calls.find((c) => c.url.endsWith("/privacy/delete"));
    expect(JSON.parse(String(sent?.init?.body))).toEqual({
      scope: "ai_history",
      confirm: "DELETE",
    });
    expect(await screen.findByText("Removed 4 ai usage records.")).toBeInTheDocument();
  });

  it("saves the token to this browser", async () => {
    stubFetch([]);
    const user = userEvent.setup();
    render(<SettingsPanel />);
    await user.type(screen.getByLabelText("Token"), "secret-1");
    await user.click(screen.getByRole("button", { name: "Save token" }));
    expect(window.localStorage.getItem(TOKEN_STORAGE_KEY)).toBe("secret-1");
    await user.click(screen.getByRole("button", { name: "Remove" }));
    expect(window.localStorage.getItem(TOKEN_STORAGE_KEY)).toBeNull();
  });
});

describe("describeCounts", () => {
  it("skips zero counts", () => {
    expect(describeCounts({ surveys: 0 })).toBe("Nothing to remove.");
    expect(describeCounts({ surveys: 2, notifications: 0 })).toBe("Removed 2 surveys.");
  });
});
