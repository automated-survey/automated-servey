import { describe, expect, it } from "vitest";

import { MISSING, formatDuration, formatMoney, formatTotals } from "@/lib/format";

describe("format", () => {
  it("shows missing money as a dash", () => {
    expect(formatMoney(null, "USD")).toBe(MISSING);
    expect(formatMoney("1.00", null)).toBe(MISSING);
  });

  it("formats ISO currencies and falls back for points", () => {
    expect(formatMoney("1.5", "USD")).toBe("$1.50");
    expect(formatMoney("250", "POINTS")).toBe("250 POINTS");
  });

  it("formats a zero amount as zero (known value)", () => {
    expect(formatMoney("0", "USD")).toBe("$0.00");
  });

  it("joins totals per currency, or null when none", () => {
    expect(formatTotals([])).toBeNull();
    expect(
      formatTotals([
        { currency: "EUR", amount: "2" },
        { currency: "USD", amount: "3.5" },
      ]),
    ).toBe("€2.00 + $3.50");
  });

  it("formats durations", () => {
    expect(formatDuration(null)).toBe(MISSING);
    expect(formatDuration(15)).toBe("15 min");
    expect(formatDuration(60)).toBe("1 h");
    expect(formatDuration(75)).toBe("1 h 15 min");
  });
});
