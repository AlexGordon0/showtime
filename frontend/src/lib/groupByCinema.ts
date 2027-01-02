import type { Showtime } from "../api/types";
import { compareFilms } from "./groupByFilm";

export type FilmShowtimes = { film: Showtime["film"]; showtimes: Showtime[] };
export type CinemaListing = {
  cinema: Showtime["cinema"];
  films: FilmShowtimes[];
};

export function groupByCinema(showtimes: Showtime[]): CinemaListing[] {
  const byCinema = Map.groupBy(showtimes, (s) => s.cinema.id);

  return [...byCinema.values()]
    .map((atCinema) => ({
      cinema: atCinema[0].cinema,
      films: groupFilms(atCinema),
    }))
    .sort(
      (a, b) =>
        a.cinema.name.localeCompare(b.cinema.name, "en-GB") ||
        a.cinema.id - b.cinema.id,
    );
}

function groupFilms(showtimes: Showtime[]): FilmShowtimes[] {
  const byFilm = Map.groupBy(showtimes, (s) => s.film.id);

  return [...byFilm.values()]
    .map((ofFilm) => ({
      film: ofFilm[0].film,
      showtimes: ofFilm,
    }))
    .sort((a, b) => compareFilms(a.film, b.film));
}
