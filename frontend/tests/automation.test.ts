import { describe, expect, it } from "vitest";

import { RUN_STATUS_LABELS, WORKFLOW_LABELS, formatInterval } from "@/features/automation/labels";

describe("automation labels", () => {
  it("formats intervals", () => {
    expect(formatInterval(15)).toBe("every 15 min");
    expect(formatInterval(180)).toBe("every 3 h");
    expect(formatInterval(1440)).toBe("every 1 d");
  });

  it("covers every workflow and status", () => {
    expect(Object.keys(WORKFLOW_LABELS)).toHaveLength(4);
    expect(RUN_STATUS_LABELS.skipped.label).toBe("Skipped");
    expect(RUN_STATUS_LABELS.timed_out.variant).toBe("danger");
  });
});
