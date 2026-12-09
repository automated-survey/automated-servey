import { describe, expect, it } from "vitest";

import { NAV_ITEMS, isActive } from "@/lib/nav";

describe("navigation", () => {
  it("has unique hrefs", () => {
    const hrefs = NAV_ITEMS.map((n) => n.href);
    expect(new Set(hrefs).size).toBe(hrefs.length);
  });

  it("matches the overview only on the root path", () => {
    expect(isActive("/", "/")).toBe(true);
    expect(isActive("/surveys", "/")).toBe(false);
  });

  it("matches nested routes", () => {
    expect(isActive("/surveys/42", "/surveys")).toBe(true);
    expect(isActive("/surveys-old", "/surveys")).toBe(false);
  });
});
