import { afterEach, describe, expect, it, vi } from "vitest";
import { formatRuntime, formatTime, todayInLondon } from "./time";

describe("formatRuntime", () => {
  it("formats minutes only when under an hour", () => {
    expect(formatRuntime(45)).toBe("45m");
  });

  it("formats whole hours without minutes", () => {
    expect(formatRuntime(120)).toBe("2h");
  });

  it("formats hours and minutes", () => {
    expect(formatRuntime(137)).toBe("2h17m");
  });

  it("does not zero-pad minutes", () => {
    expect(formatRuntime(65)).toBe("1h5m");
  });
});

describe("formatTime", () => {
  // CI machines run in UTC, and London == UTC in winter, so a winter-only
  // test would pass even if the timezone conversion were missing.
  it("converts to London time during BST", () => {
    expect(formatTime("2026-07-01T18:00:00Z")).toBe("19:00");
  });

  it("matches UTC during GMT", () => {
    expect(formatTime("2026-12-01T18:00:00Z")).toBe("18:00");
  });

  it("respects the offset in the input string", () => {
    expect(formatTime("2026-07-01T19:30:00+01:00")).toBe("19:30");
  });

  it("zero-pads hours and minutes", () => {
    expect(formatTime("2026-12-01T09:05:00Z")).toBe("09:05");
  });
});

describe("todayInLondon", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("returns an ISO date", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-15T12:00:00Z"));
    expect(todayInLondon()).toBe("2026-12-15");
  });

  it("uses London's date, not UTC's, just after midnight in BST", () => {
    vi.useFakeTimers();
    // 23:30 UTC is already 00:30 the next day in London.
    vi.setSystemTime(new Date("2026-07-01T23:30:00Z"));
    expect(todayInLondon()).toBe("2026-07-02");
  });

  it("stays on the same day just before midnight in GMT", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-15T23:59:00Z"));
    expect(todayInLondon()).toBe("2026-12-15");
  });
});
