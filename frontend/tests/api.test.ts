import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, api, toQueryString } from "@/lib/api";

afterEach(() => vi.unstubAllGlobals());

function mockFetch(status: number, body: unknown) {
  const fn = vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

describe("toQueryString", () => {
  it("repeats arrays and skips empty values", () => {
    expect(toQueryString({ status: ["available", "completed"], q: "", page: 2 })).toBe(
      "?status=available&status=completed&page=2",
    );
    expect(toQueryString({})).toBe("");
  });
});

describe("api client", () => {
  it("surfaces a string detail from the API", async () => {
    mockFetch(409, { detail: "Duplicate: survey #3 already has this URL on this platform" });
    await expect(api.createSurvey({ platform_id: 1, title: "x" })).rejects.toEqual(
      new ApiError(409, "Duplicate: survey #3 already has this URL on this platform"),
    );
  });

  it("flattens validation errors", async () => {
    mockFetch(422, {
      detail: [{ loc: ["body", "title"], msg: "String should have at least 1 character" }],
    });
    await expect(api.createSurvey({ platform_id: 1, title: "" })).rejects.toThrow(
      "title: String should have at least 1 character",
    );
  });

  it("sends status changes as JSON", async () => {
    const fn = mockFetch(200, { id: 1 });
    await api.changeStatus(1, "completed", "done");
    const [url, init] = fn.mock.calls[0] as [string, RequestInit];
    expect(url).toMatch(/\/api\/v1\/surveys\/1\/status$/);
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body as string)).toEqual({ status: "completed", note: "done" });
  });
});
