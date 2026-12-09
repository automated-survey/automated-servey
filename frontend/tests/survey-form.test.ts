import { describe, expect, it } from "vitest";

import { EMPTY_FORM, formToInput } from "@/features/surveys/survey-form";

const base = { ...EMPTY_FORM, platform_id: "1", title: "  Coffee  " };

describe("formToInput", () => {
  it("turns empty fields into null, never zero", () => {
    expect(formToInput(base)).toEqual({
      platform_id: 1,
      title: "Coffee",
      external_id: null,
      survey_url: null,
      estimated_reward: null,
      reward_currency: null,
      estimated_duration_minutes: null,
      time_spent_minutes: null,
      expires_at: null,
      description: null,
      status: "available",
    });
  });

  it("keeps reward with an upper-cased currency", () => {
    const r = formToInput({ ...base, estimated_reward: "1.5", reward_currency: "eur" });
    expect(r).toMatchObject({ estimated_reward: "1.5", reward_currency: "EUR" });
  });

  it.each([
    [{ platform_id: "" }, "Choose a platform."],
    [{ title: "  " }, "Title is required."],
    [{ time_spent_minutes: "-3" }, "Time spent must be a whole number of minutes (0 to 1440)."],
    [{ time_spent_minutes: "2000" }, "Time spent must be a whole number of minutes (0 to 1440)."],
    [{ estimated_reward: "1.234" }, "Reward must be a number with at most 2 decimals."],
    [{ estimated_reward: "abc" }, "Reward must be a number with at most 2 decimals."],
    [{ estimated_reward: "2", reward_currency: " " }, "Add a currency for the reward."],
    [{ estimated_duration_minutes: "0" }, "Duration must be a whole number of minutes."],
    [{ estimated_duration_minutes: "2.5" }, "Duration must be a whole number of minutes."],
  ])("rejects %o", (patch, message) => {
    expect(formToInput({ ...base, ...patch })).toBe(message);
  });

  it("converts expiry to an ISO timestamp with timezone", () => {
    const r = formToInput({ ...base, expires_at: "2027-01-15T09:30" });
    expect(typeof r).toBe("object");
    expect((r as { expires_at: string }).expires_at).toMatch(/Z$/);
  });
});
