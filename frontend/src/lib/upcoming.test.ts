import { describe, expect, it } from "vitest";
import type { Showtime } from "../api/types";
import { upcoming } from "./upcoming";

function showtimeAt(starts_at: string): Showtime {
  return {
    id: 1,
    starts_at,
    formats: [],
    event: null,
    screen: null,
    booking_url: null,
    cinema: {
      id: 10,
      name: "Vue Accrington",
      chain: {
        id: 1,
        slug: "vue",
        name: "Vue",
        website: "https://www.myvue.com",
      },
    },
    film: { id: 1, title: "Arrival", runtime_minutes: null, certificate: null },
  };
}

// The start times that are still shown when the clock reads `now`.
function visibleAt(now: string, starts: string[]): string[] {
  return upcoming(starts.map(showtimeAt), Date.parse(now)).map(
    (s) => s.starts_at,
  );
}

describe("upcoming", () => {
  it("keeps only later showings, in their original order", () => {
    const starts = [
      "2026-12-15T14:00:00Z",
      "2026-12-15T19:00:00Z",
      "2026-12-15T21:00:00Z",
    ];

    expect(visibleAt("2026-12-15T18:00:00Z", starts)).toEqual([
      "2026-12-15T19:00:00Z",
      "2026-12-15T21:00:00Z",
    ]);
  });

  it("hides a showing at its exact start time, not before", () => {
    const starts = ["2026-12-15T18:00:00Z"];

    expect(visibleAt("2026-12-15T17:59:59Z", starts)).toEqual(starts);
    expect(visibleAt("2026-12-15T18:00:00Z", starts)).toEqual([]);
  });

  // 19:30 BST is 18:30 UTC, so ignoring the offset would be an hour out.
  it("respects a summer time offset", () => {
    const starts = ["2026-07-01T19:30:00+01:00"];

    expect(visibleAt("2026-07-01T18:29:00Z", starts)).toEqual(starts);
    expect(visibleAt("2026-07-01T18:31:00Z", starts)).toEqual([]);
  });
});
