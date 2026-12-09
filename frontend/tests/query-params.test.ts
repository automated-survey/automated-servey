import { describe, expect, it } from "vitest";

import { PAGE_SIZE, parseSurveyQuery, withParams } from "@/features/surveys/query-params";

describe("parseSurveyQuery", () => {
  it("applies defaults", () => {
    expect(parseSurveyQuery(new URLSearchParams())).toEqual({
      q: undefined,
      status: undefined,
      platform_id: undefined,
      sort: "discovered_at",
      order: "desc",
      page: 1,
      page_size: PAGE_SIZE,
    });
  });

  it("keeps valid values and drops unknown ones", () => {
    const q = parseSurveyQuery(
      new URLSearchParams(
        "q=%20coffee%20&status=available&status=paid&platform_id=2&platform_id=x&sort=title&order=asc&page=3",
      ),
    );
    expect(q.q).toBe("coffee");
    expect(q.status).toEqual(["available"]);
    expect(q.platform_id).toEqual([2]);
    expect(q.sort).toBe("title");
    expect(q.order).toBe("asc");
    expect(q.page).toBe(3);
  });

  it("rejects a bad sort and page", () => {
    const q = parseSurveyQuery(new URLSearchParams("sort=drop_table&page=-1"));
    expect(q.sort).toBe("discovered_at");
    expect(q.page).toBe(1);
  });
});

describe("withParams", () => {
  it("resets the page when a filter changes", () => {
    const next = withParams(new URLSearchParams("page=4&q=a"), { status: "completed" });
    expect(next.get("page")).toBeNull();
    expect(next.get("status")).toBe("completed");
    expect(next.get("q")).toBe("a");
  });

  it("keeps the page when paging and removes empty values", () => {
    const next = withParams(new URLSearchParams("q=a"), { page: "2", q: "" });
    expect(next.toString()).toBe("page=2");
  });
});
