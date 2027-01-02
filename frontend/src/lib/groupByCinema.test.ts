import { describe, expect, it } from "vitest";
import type { Showtime } from "../api/types";
import { groupByCinema } from "./groupByCinema";

type Ref = { id: number; name: string };

const bath = { id: 20, name: "Bath" };
const york = { id: 10, name: "York" };
const arrival = { id: 2, name: "Arrival" };
const brazil = { id: 1, name: "Brazil" };

let nextId = 1;

// Builds new cinema and film objects every time, as parsing the API's JSON does.
function makeShowtime(cinema: Ref, film: Ref): Showtime {
  return {
    id: nextId++,
    starts_at: "2026-12-15T18:00:00Z",
    formats: [],
    event: null,
    screen: null,
    booking_url: null,
    cinema: {
      id: cinema.id,
      name: cinema.name,
      chain: {
        id: 1,
        slug: "vue",
        name: "Vue",
        website: "https://www.myvue.com",
      },
    },
    film: {
      id: film.id,
      title: film.name,
      runtime_minutes: null,
      certificate: null,
    },
  };
}

// Only the ids, so a whole result can be compared at once.
function outline(showtimes: Showtime[]) {
  return groupByCinema(showtimes).map(({ cinema, films }) => ({
    cinema: cinema.id,
    films: films.map((f) => ({
      film: f.film.id,
      showtimes: f.showtimes.map((s) => s.id),
    })),
  }));
}

describe("groupByCinema", () => {
  it("returns an empty list for no showtimes", () => {
    expect(groupByCinema([])).toEqual([]);
  });

  it("groups by cinema, then film, keeping showings in input order", () => {
    const a = makeShowtime(bath, arrival);
    const b = makeShowtime(york, arrival);
    const c = makeShowtime(bath, brazil);
    const d = makeShowtime(bath, arrival);

    expect(outline([a, b, c, d])).toEqual([
      {
        cinema: bath.id,
        films: [
          { film: arrival.id, showtimes: [a.id, d.id] },
          { film: brazil.id, showtimes: [c.id] },
        ],
      },
      {
        cinema: york.id,
        films: [{ film: arrival.id, showtimes: [b.id] }],
      },
    ]);
  });

  // The ids run the other way to the names, so sorting by id would fail.
  it("sorts cinemas by name and films by title", () => {
    const groups = groupByCinema([
      makeShowtime(york, arrival),
      makeShowtime(bath, brazil),
      makeShowtime(bath, arrival),
    ]);

    expect(groups.map((g) => g.cinema.name)).toEqual(["Bath", "York"]);
    expect(groups[0].films.map((f) => f.film.title)).toEqual([
      "Arrival",
      "Brazil",
    ]);
  });

  it("keeps cinemas with the same name separate, ordered by id", () => {
    const otherBath = { id: 30, name: "Bath" };

    const groups = groupByCinema([
      makeShowtime(otherBath, arrival),
      makeShowtime(bath, arrival),
    ]);

    expect(groups.map((g) => g.cinema.id)).toEqual([20, 30]);
  });

  it("keeps films with the same title separate, ordered by id", () => {
    const remake = { id: 7, name: "Arrival" };

    const [group] = groupByCinema([
      makeShowtime(bath, remake),
      makeShowtime(bath, arrival),
    ]);

    expect(group.films.map((f) => f.film.id)).toEqual([2, 7]);
  });
});
