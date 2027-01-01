import { describe, expect, it } from "vitest";
import type { Showtime } from "../api/types";
import { groupByFilm } from "./groupByFilm";

type FilmRef = Showtime["film"];
type CinemaRef = Showtime["cinema"];

function film(id: number, title: string): FilmRef {
  return { id, title, runtime_minutes: null, certificate: null };
}

function cinema(id: number, name: string): CinemaRef {
  return {
    id,
    name,
    chain: {
      id: 1,
      slug: "vue",
      name: "Vue",
      website: "https://www.myvue.com",
    },
  };
}

const filmA = film(1, "Arrival");
const filmB = film(2, "Brazil");
const cinemaX = cinema(10, "Vue Accrington");
const cinemaY = cinema(20, "Vue Bolton");

let nextId = 1;

// Partial<T> makes every field optional, so each test spells out only
// the fields it cares about.
function makeShowtime(overrides: Partial<Showtime> = {}): Showtime {
  return {
    id: nextId++,
    starts_at: "2026-12-15T18:00:00Z",
    formats: [],
    event: null,
    screen: null,
    booking_url: null,
    cinema: cinemaX,
    film: filmA,
    ...overrides,
  };
}

const ids = (showtimes: Showtime[]) => showtimes.map((s) => s.id);

describe("groupByFilm", () => {
  it("returns an empty list for no showtimes", () => {
    expect(groupByFilm([])).toEqual([]);
  });

  it("puts one film at one cinema into a single group, keeping input order", () => {
    const showtimes = [
      makeShowtime({ starts_at: "2026-12-15T14:00:00Z" }),
      makeShowtime({ starts_at: "2026-12-15T17:00:00Z" }),
      makeShowtime({ starts_at: "2026-12-15T20:00:00Z" }),
    ];

    const groups = groupByFilm(showtimes);

    expect(groups).toHaveLength(1);
    expect(groups[0].film).toEqual(filmA);
    expect(groups[0].cinemas).toHaveLength(1);
    expect(groups[0].cinemas[0].cinema).toEqual(cinemaX);
    expect(ids(groups[0].cinemas[0].showtimes)).toEqual(ids(showtimes));
  });

  it("splits one film into a group per cinema", () => {
    const x1 = makeShowtime({ cinema: cinemaX });
    const y1 = makeShowtime({ cinema: cinemaY });
    const x2 = makeShowtime({ cinema: cinemaX });

    const [group] = groupByFilm([x1, y1, x2]);

    expect(group.cinemas.map((c) => c.cinema.id)).toEqual([10, 20]);
    expect(ids(group.cinemas[0].showtimes)).toEqual([x1.id, x2.id]);
    expect(ids(group.cinemas[1].showtimes)).toEqual([y1.id]);
  });

  it("orders cinemas within a film by their earliest showing", () => {
    // Input is sorted by starts_at (the API guarantees this), and Bolton
    // shows first, so it comes first even though Accrington's id is lower.
    const showtimes = [
      makeShowtime({ cinema: cinemaY, starts_at: "2026-12-15T12:00:00Z" }),
      makeShowtime({ cinema: cinemaX, starts_at: "2026-12-15T15:00:00Z" }),
    ];

    const [group] = groupByFilm(showtimes);

    expect(group.cinemas.map((c) => c.cinema.id)).toEqual([20, 10]);
  });

  it("sorts films by title regardless of input order", () => {
    const showtimes = [
      makeShowtime({ film: filmB, starts_at: "2026-12-15T12:00:00Z" }),
      makeShowtime({ film: filmA, starts_at: "2026-12-15T15:00:00Z" }),
    ];

    const groups = groupByFilm(showtimes);

    expect(groups.map((g) => g.film.title)).toEqual(["Arrival", "Brazil"]);
  });

  it("sorts titles case-insensitively", () => {
    const lower = film(3, "aardvark");
    const showtimes = [
      makeShowtime({ film: filmB }),
      makeShowtime({ film: lower }),
    ];

    const groups = groupByFilm(showtimes);

    expect(groups.map((g) => g.film.id)).toEqual([3, 2]);
  });

  it("keeps films with the same title separate, ordered by id", () => {
    const remake = film(7, "Arrival");
    const showtimes = [
      makeShowtime({ film: remake }),
      makeShowtime({ film: filmA }),
    ];

    const groups = groupByFilm(showtimes);

    expect(groups.map((g) => g.film.id)).toEqual([1, 7]);
  });

  it("does not mix showtimes between films at the same cinema", () => {
    const a = makeShowtime({ film: filmA });
    const b = makeShowtime({ film: filmB });

    const groups = groupByFilm([a, b]);

    expect(ids(groups[0].cinemas[0].showtimes)).toEqual([a.id]);
    expect(ids(groups[1].cinemas[0].showtimes)).toEqual([b.id]);
  });

  it("does not modify its input", () => {
    const showtimes = [
      makeShowtime({ film: filmB }),
      makeShowtime({ film: filmA }),
    ];
    const before = ids(showtimes);

    groupByFilm(showtimes);

    expect(ids(showtimes)).toEqual(before);
  });
});
