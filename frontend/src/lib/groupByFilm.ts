import type { Showtime } from "../api/types";

export type CinemaGroup = { cinema: Showtime["cinema"]; showtimes: Showtime[] };
export type FilmGroup = { film: Showtime["film"]; cinemas: CinemaGroup[] };

type FilmEntry = {
  film: Showtime["film"];
  cinemasById: Map<number, CinemaGroup>;
};
export function groupByFilm(showtimes: Showtime[]): FilmGroup[] {
  const filmMap = new Map<number, FilmEntry>();

  for (const showtime of showtimes) {
    const filmId = showtime.film.id;
    let filmEntry = filmMap.get(filmId);

    if (!filmEntry) {
      filmEntry = {
        film: showtime.film,
        cinemasById: new Map<number, CinemaGroup>(),
      };
      filmMap.set(filmId, filmEntry);
    }

    const cinemaId = showtime.cinema.id;
    let cinemaGroup = filmEntry.cinemasById.get(cinemaId);

    if (!cinemaGroup) {
      cinemaGroup = {
        cinema: showtime.cinema,
        showtimes: [],
      };
      filmEntry.cinemasById.set(cinemaId, cinemaGroup);
    }

    cinemaGroup.showtimes.push(showtime);
  }

  // showtimes already sorted by start time
  // cinemas for films are sorted by earliest showtime as map preserves insertion order
  return [...filmMap.values()]
    .map(({ film, cinemasById }) => ({
      film,
      cinemas: [...cinemasById.values()],
    }))
    .sort(
      (a, b) =>
        a.film.title.localeCompare(b.film.title, "en-GB") ||
        a.film.id - b.film.id,
    );
}
