import { describe, expect, test } from "bun:test";
import "./history.js";

const {
  buildReportQuery,
  chartBarHeight,
  formatNumber,
  parseQueryState,
} = globalThis.HistoryUI;

// Stands in for GET /operations, which the page loads before parsing filters.
const CATALOGUE = ["", "addition", "subtraction", "multiplication", "division"];

describe("history query state", () => {
  test("accepts supported filters and normalizes the page", () => {
    expect(
      parseQueryState(
        "?period=7d&operation=division&sort=result_desc&page=2&search=42",
        CATALOGUE,
      ),
    ).toEqual({
      period: "7d",
      operation: "division",
      search: "42",
      sort: "result_desc",
      page: 2,
      page_size: 8,
    });
  });

  test("falls back from unsafe or unsupported query values", () => {
    const state = parseQueryState(
      "?period=forever&operation=logarithm&sort=random&page=-4",
      CATALOGUE,
    );
    expect(state.period).toBe("30d");
    expect(state.operation).toBe("");
    expect(state.sort).toBe("newest");
    expect(state.page).toBe(1);
  });

  test("drops an operation the loaded catalogue does not contain", () => {
    expect(
      parseQueryState("?operation=division", ["", "addition"]).operation,
    ).toBe("");
  });

  test("builds an encoded API query", () => {
    const query = buildReportQuery({
      period: "30d",
      operation: "addition",
      search: "18 + 24",
      sort: "newest",
      page: 1,
      page_size: 8,
    });
    expect(query).toContain("operation=addition");
    expect(query).toContain("search=18+%2B+24");
    expect(query).toContain("page_size=8");
  });
});

describe("history presentation helpers", () => {
  test("formats report numbers without meaningless precision", () => {
    expect(formatNumber(42)).toBe("42");
    expect(formatNumber(12.34567)).toBe("12.3457");
    expect(formatNumber(null)).toBe("—");
  });

  test("keeps empty chart days visible and scales active days", () => {
    expect(chartBarHeight(0, 4)).toBe(4);
    expect(chartBarHeight(1, 4)).toBe(25);
    expect(chartBarHeight(4, 4)).toBe(100);
  });
});
