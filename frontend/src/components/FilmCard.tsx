import type { FilmGroup } from "../lib/groupByFilm";
import { TimeChip } from "./TimeChip";
import { formatRuntime } from "../lib/time";

type Props = { group: FilmGroup };

export function FilmCard({ group: { film, cinemas } }: Props) {
  const meta = [
    film.certificate,
    film.runtime_minutes != null ? formatRuntime(film.runtime_minutes) : null,
  ]
    .filter((x) => x != null)
    .join(" · ");

  return (
    <article>
      <h2>{film.title}</h2>
      <p>{meta}</p>
      <ul>
        {cinemas.map(({ cinema, showtimes }) => (
          <li key={cinema.id}>
            <h3>{cinema.name}</h3>
            <ul>
              {showtimes.map((s) => (
                <li key={s.id}>
                  <TimeChip showtime={s} />
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
    </article>
  );
}
