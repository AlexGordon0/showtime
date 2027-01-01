import { describe, expect, it } from "vitest";
import { parseCinemaIds } from "./selectedCinemas";

describe("parseCinemaIds", () => {
  it("returns the saved ids in order", () => {
    expect(parseCinemaIds("[20,3,10]")).toEqual([20, 3, 10]);
  });

  it("returns no ids when nothing has been saved", () => {
    expect(parseCinemaIds(null)).toEqual([]);
  });

  it.each(["", "banana", "[1,2"])("ignores invalid JSON: %j", (raw) => {
    expect(parseCinemaIds(raw)).toEqual([]);
  });

  // JSON.parse accepts all of these, so only the array check catches them.
  it.each(["null", "5", '"12"', '{"ids":[1]}'])(
    "ignores JSON that isn't a list: %s",
    (raw) => {
      expect(parseCinemaIds(raw)).toEqual([]);
    },
  );

  it("keeps only the whole numbers in a mixed list", () => {
    expect(parseCinemaIds('[1,"2",null,3.5,[4],5]')).toEqual([1, 5]);
  });
});
