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
    <article className="rounded-lg border border-slate-200 bg-white p-4">
      <header className="flex flex-wrap items-baseline justify-between gap-x-3">
        <h2 className="text-lg font-semibold">{film.title}</h2>
        {meta && <p className="text-sm text-slate-500">{meta}</p>}
      </header>
      <ul>
        {cinemas.map(({ cinema, showtimes }) => (
          <li key={cinema.id}>
            <h3 className="mt-3 text-sm font-medium">
              {cinema.name}{" "}
              <span className="font-normal text-slate-500">
                {cinema.chain.name}
              </span>
            </h3>
            <ul className="mt-1 flex flex-wrap gap-2">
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
